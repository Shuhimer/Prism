from concurrent.futures import Future
import json
import math
import time

import numpy as np
import polars as pl
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app import assets, jobs, storage
from app.cluster import operations, repository
from app.features.analytics import feature_screening as screening
from app.features.datasets.api import feature_screening
from app.main import app


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')

    def save(data):
        frame = pl.DataFrame(data)
        frame.write_parquet(tmp_path / 'data.parquet')
        # The screening route needs the authorized dataset definition and
        # native schema, so fixture registration can skip ingestion profiling.
        with storage.connect() as connection:
            connection.execute(
                'INSERT INTO datasets (id,name,created_at,rows,columns,content,definition) VALUES (?,?,?,?,?,?,?)',
                ('test', 'Fixture', '2026-01-01', frame.height, frame.width, b'',
                 json.dumps({'kind': 'file', 'path': 'data.parquet'})),
            )
        return 'test'

    return save


def _complete(identifier, target, **options):
    response = feature_screening(identifier, screening.FeatureScreeningRequest(target=target, **options), None)
    assert response.status_code == 202
    job = json.loads(response.body)
    assert job['kind'] == 'feature_screening'
    deadline = time.monotonic() + 15
    while job['status'] not in {'succeeded', 'failed', 'cancelled'}:
        assert time.monotonic() < deadline, job
        time.sleep(0.02)
        job = jobs.get(job['id'])
    return job


def _result(identifier, target, **options):
    job = _complete(identifier, target, **options)
    assert job['status'] == 'succeeded', job
    return job['result']['value']


def test_ranks_the_late_signal_among_all_thousand_columns(dataset):
    rng = np.random.default_rng(182)
    source_rows = 120
    target = rng.normal(size=source_rows)
    data = {f'noise_{i:04d}': rng.normal(size=source_rows) for i in range(998)}
    target_name = 'Y "outcome"'
    data[target_name] = target
    data['late_signal'] = -2 * target + 3
    result = _result(dataset(data), target_name)
    assert result['target'] == target_name
    assert result['score_kind'] == 'absolute_pearson'
    assert result['source_rows'] == result['sampled_rows'] == source_rows
    candidates = result['candidates']
    assert len(candidates) == 1000
    assert candidates[0] == {
        'column': 'late_signal', 'score': pytest.approx(1.0), 'valid_rows': 120, 'reason': None,
    }
    assert candidates[-1] == {
        'column': target_name, 'score': None, 'valid_rows': 120, 'reason': 'target',
    }
    scores = [column['score'] for column in candidates[:-1]]
    assert scores == sorted(scores, reverse=True)


def test_classification_ranks_the_late_signal_among_all_thousand_columns(dataset):
    rng = np.random.default_rng(186)
    source_rows = 120
    category_codes = np.arange(source_rows) % 3
    data = {f'noise_{i:04d}': rng.normal(size=source_rows) for i in range(998)}
    data['labels'] = np.choose(category_codes, ['poor', 'excellent', 'fair'])
    data['late_signal'] = np.choose(category_codes, [2.0, -1.0, 5.0])
    result = _result(dataset(data), 'labels', task='classification')
    assert result['score_kind'] == 'correlation_ratio'
    assert len(result['candidates']) == 1000
    assert result['candidates'][0] == {
        'column': 'late_signal', 'score': pytest.approx(1.0), 'valid_rows': source_rows, 'reason': None,
    }
    assert result['candidates'][-1]['column'] == 'labels'
    assert result['candidates'][-1]['reason'] == 'target'


def test_classification_eta_is_unchanged_by_numeric_class_code_permutations(dataset):
    base = 2**62
    identifier = dataset({
        'feature': [1, 3, 5, 7, 9, 11],
        'original': [base + 1, base + 1, base + 2, base + 2, base + 3, base + 3],
        'permuted': [base + 7, base + 7, base + 9, base + 9, base + 5, base + 5],
    })
    scores = []
    for target in ('original', 'permuted'):
        result = _result(identifier, target, task='classification')
        feature = next(item for item in result['candidates'] if item['column'] == 'feature')
        assert feature['valid_rows'] == 6 and feature['reason'] is None
        scores.append(feature['score'])
    assert scores[0] == scores[1] == pytest.approx(math.sqrt(64 / 70))


def test_classification_excludes_high_cardinality_and_inadequate_class_support(dataset):
    source_rows = 30
    identifier = dataset({
        'feature': list(range(source_rows)),
        'sparse_feature': [None] * 14 + list(range(16)),
        'category': [0.5] * 15 + [1.0] * 14 + [np.inf],
        'boolean_category': [False] * 29 + [True],
        'row_code': list(range(source_rows)),
        'constant': ['same'] * source_rows,
    })

    def candidate(target, feature):
        result = _result(identifier, target, task='classification')
        return next(item for item in result['candidates'] if item['column'] == feature)

    assert candidate('category', 'feature')['valid_rows'] == 29
    sparse = candidate('category', 'sparse_feature')
    assert sparse['reason'] == 'insufficient_class_support' and sparse['valid_rows'] == 15
    assert candidate('boolean_category', 'feature')['reason'] == 'insufficient_class_support'
    assert candidate('row_code', 'feature')['reason'] == 'too_many_classes'
    assert candidate('constant', 'feature')['reason'] == 'constant_target'


def test_scores_pairwise_finite_rows_and_explains_exclusions(dataset):
    data = {
        'target': [1.0, 2.0, 3.0, 3.0, 3.0, np.inf, None, np.nan],
        'missing_feature': [2.0, float('nan'), 6.0, 6.0, np.inf, 9.0, 10.0, 11.0],
        'one_pair': [1.0, None, None, None, None, 8.0, 10.0, 11.0],
        'constant_x': [8.0] * 8,
        'constant_y': [None, None, 4.0, 3.0, 2.0, 8.0, 10.0, 11.0],
        'category': ['1'] * 8,
    }
    identifier = dataset(data)
    by_name = {item['column']: item for item in _result(identifier, 'target')['candidates']}
    expected = {
        'target': (None, 5, 'target'),
        'missing_feature': (pytest.approx(1.0), 3, None),
        'one_pair': (None, 1, 'insufficient_pairs'),
        'constant_x': (None, 5, 'constant_feature'),
        'constant_y': (None, 3, 'constant_target'),
        'category': (None, None, 'non_numeric'),
    }
    assert {name: (c['score'], c['valid_rows'], c['reason']) for name, c in by_name.items()} == expected
    for invalid in ['category', 'unknown', '']:
        failed = _complete(identifier, invalid)
        assert failed['status'] == 'failed' and 'numeric outcome column' in failed['error']
    with pytest.raises(ValidationError):
        screening.FeatureScreeningRequest.model_validate({})


def test_reuses_seeded_reservoir_across_batches_and_enforces_cell_budget(dataset, monkeypatch):
    monkeypatch.setattr(screening, 'SAMPLE_CELLS', 2_500)
    source_rows = 600
    target = np.arange(source_rows, dtype=float)
    signal = target.copy()
    signal[target < 300] = np.nan
    data = {'target': target, 'signal_early': signal}
    data.update({f'intervening_{i}': target for i in range(47)})
    data['signal_late'] = signal
    identifier = dataset(data)
    result = _result(identifier, 'target')
    assert _result(identifier, 'target') == result
    assert result['source_rows'] == source_rows
    assert result['sampled_rows'] == 50
    candidates = {item['column']: item for item in result['candidates']}
    first = candidates['signal_early']
    late = candidates['signal_late']
    assert 0 < first['valid_rows'] == late['valid_rows'] < 50
    assert first['score'] == late['score'] == pytest.approx(1.0)


def test_extreme_finite_coordinates_and_constant_outcome(dataset):
    identifier = dataset({
        'y': [-1e308, -1e308, 1e308, 1e308],
        'x': [1e308, 1e308, -1e308, -1e308],
        'constant': [1.0] * 4,
    })
    result = _result(identifier, 'y')
    assert result['candidates'][0]['score'] == pytest.approx(1.0)
    constant_result = _result(identifier, 'constant')
    assert {item['reason'] for item in constant_result['candidates']} == {'constant_target', 'target'}


def test_dataset_authorization_is_checked_before_screening(dataset, monkeypatch):
    identifier = dataset({'x': [1, 2, 3], 'target': [2, 4, 6]})

    def deny(kind, identifier):
        if kind == 'dataset' and identifier == 'test':
            raise HTTPException(403, 'Forbidden')

    monkeypatch.setattr(assets, 'visible', deny)
    with pytest.raises(HTTPException) as raised:
        feature_screening(identifier, screening.FeatureScreeningRequest(target='target'), None)
    assert raised.value.status_code == 403


def test_portable_worker_returns_the_same_job_result(dataset):
    identifier = dataset({'x': [1, 2, 3], 'target': [2, 4, 6]})
    result = _result(identifier, 'target')
    assert 'feature_screening' in repository.KINDS
    assert operations.execute('feature_screening', {
        'identifier': identifier, 'spec': {'target': 'target'},
    }) == {'value': result}


def test_queued_screen_can_be_cancelled_in_local_mode(dataset, monkeypatch):
    identifier = dataset({'x': [1, 2, 3], 'target': [2, 4, 6]})
    pending = Future()
    monkeypatch.setattr(jobs.EXECUTOR, 'submit', lambda _: pending)
    response = feature_screening(identifier, screening.FeatureScreeningRequest(target='target'), None)
    job = json.loads(response.body)
    assert job['status'] == 'queued'
    assert jobs.cancel_agent(job['id'])['status'] == 'cancelled'
    assert pending.cancelled()


def test_openapi_registers_the_screening_request():
    operation = app.openapi()['paths']['/api/datasets/{identifier}/feature-screening']['post']
    schema = operation['requestBody']['content']['application/json']['schema']
    assert schema['$ref'].endswith('/FeatureScreeningRequest')
    assert '202' in operation['responses']
