"""Foundational methods share conservative, metadata-only input screening."""
from copy import deepcopy

import pandas as pd
import pytest

from app import engine, storage
from app.analysis import AnalysisConfig
from app.features.analytics.availability import evaluate
from app.features.analytics.feature_candidates import rank, recommend
from app.features.datasets.statistics import candidate_stats


def profile(rows=20):
    return {'id': 'foundation', 'rows': rows, 'statistics_version': 1,
        'columns': [
            {'name': 'x', 'dtype': 'DOUBLE', 'numeric': True, 'missing': 0,
             'unique': rows, 'unique_approximate': False},
            {'name': 'count', 'dtype': 'BIGINT', 'numeric': True, 'missing': 0,
             'unique': 1, 'unique_approximate': False},
            {'name': 'state', 'dtype': 'VARCHAR', 'numeric': False, 'missing': 0,
             'unique': 1, 'unique_approximate': False},
        ],
        'summary': [
            {'column': 'x', 'count': rows, 'min': 0, 'max': rows - 1,
             'unique_finite': rows, 'unique_approximate': False,
             'std': 2, 'mean': 5, 'non_binary': max(0, rows - 2)},
            {'column': 'count', 'count': rows, 'min': 3, 'max': 3,
             'unique_finite': 1, 'unique_approximate': False,
             'std': 0, 'mean': 3, 'non_binary': rows},
        ]}


def status(data, method, role, name, **settings):
    return evaluate(data, AnalysisConfig(method=method, **settings))['roles'][role][name]['status']


@pytest.mark.parametrize('method', ['binomial_test', 'chi_square_gof'])
def test_single_categorical_method_accepts_one_native_state_and_one_column(method):
    data = profile(rows=1)
    data['columns'] = [data['columns'][2]]
    data['summary'] = []
    config = AnalysisConfig(method=method, features=['state'], positive_category='["string","absent"]')
    result = evaluate(data, config)
    assert result['methods'][method]['status'] == 'eligible'
    assert result['roles']['features']['state']['status'] == 'eligible'
    assert set(result['roles']) == {'features'}
    assert result['config_issues'] == []
    recommendation = rank(data['columns'], {}, 1, config)
    assert recommendation['selected'] == ['state']
    assert recommendation['minimum_features'] == recommendation['maximum_features'] == 1
    assert recommendation['minimum_valid_rows'] == 1


@pytest.mark.parametrize(('method', 'limit'), [('binomial_test', 2), ('chi_square_gof', 20)])
def test_single_category_limits_use_exact_native_cardinality_only(method, limit):
    data = profile()
    data['columns'][2]['unique'] = limit + 1
    assert status(data, method, 'features', 'state') == 'unavailable'
    config = AnalysisConfig(method=method)
    found = lambda result: next(item for item in result['candidates'] if item['column'] == 'state')
    assert not found(rank(data['columns'], candidate_stats(data), data['rows'], config))['eligible']
    data['columns'][2]['unique_approximate'] = True
    assert status(data, method, 'features', 'state') == 'unknown'
    assert found(rank(data['columns'], candidate_stats(data), data['rows'], config))['eligible']
    data['columns'][2]['dtype'] = 'TIMESTAMP'
    assert status(data, method, 'features', 'state') == 'unavailable'


def test_numeric_category_uses_native_cardinality_not_rounded_float_coordinates():
    data = profile()
    data['columns'][1].update(unique=3)
    data['summary'][1].update(min=2**53, max=2**53, unique_finite=1)
    assert status(data, 'binomial_test', 'features', 'count') == 'unavailable'
    config = AnalysisConfig(method='binomial_test')
    item = next(item for item in rank(data['columns'], candidate_stats(data), 20, config)['candidates'] if item['column'] == 'count')
    assert not item['eligible'] and 'category_limit' in item['reasons']


def test_sign_constants_depend_on_selected_reference_and_remain_discoverable():
    data = profile()
    assert status(data, 'sign_test', 'features', 'count', null_median=0) == 'eligible'
    assert status(data, 'sign_test', 'features', 'count', null_median=3) == 'unavailable'
    data['columns'] = [data['columns'][1]]
    data['summary'] = [data['summary'][1]]
    assert evaluate(data)['methods']['sign_test']['status'] == 'eligible'
    assert rank(data['columns'], candidate_stats(data), 20, AnalysisConfig(method='sign_test'))['selected'] == ['count']
    assert rank(data['columns'], candidate_stats(data), 20, AnalysisConfig(method='sign_test', null_median=3))['selected'] == []
    # Float64 metadata cannot prove native large-integer equality to a null.
    data['summary'][0].update(min=2**54, max=2**54)
    assert status(data, 'sign_test', 'features', 'count', null_median=2**54) != 'unavailable'


@pytest.mark.parametrize(('dtype', 'low', 'high', 'expected'), [
    ('BIGINT', 3, 3, 'eligible'),
    ('DOUBLE', 3, 3, 'eligible'),
    ('BIGINT', 0, 0, 'unavailable'),
    ('DOUBLE', 0, 0, 'unavailable'),
    ('DOUBLE', -1, 3, 'unavailable'),
    ('DOUBLE', 0.5, 3, 'unavailable'),
    ('DOUBLE', 0, 3.5, 'unavailable'),
    ('DOUBLE', 0, 3, 'unknown'),
    ('DECIMAL(10,0)', 0, 3, 'eligible'),
])
def test_poisson_target_uses_count_domain_not_generic_target_variation(dtype, low, high, expected):
    data = profile()
    data['columns'][1].update(dtype=dtype, unique=1 if low == high else 4)
    data['summary'][1].update(min=low, max=high, unique_finite=1 if low == high else 4)
    original = deepcopy(data)
    assert status(data, 'poisson_regression', 'target', 'count', features=['x'], target='count') == expected
    assert data == original
    if expected == 'eligible':
        assert evaluate(data, AnalysisConfig(method='poisson_regression', features=['x'], target='count'))['config_issues'] == []
    data.pop('statistics_version')
    assert status(data, 'poisson_regression', 'target', 'count') == 'unknown'


def test_poisson_missing_domain_evidence_stays_selectable():
    data = profile()
    data['summary'][1].pop('min')
    assert status(data, 'poisson_regression', 'target', 'count') == 'unknown'
    result = rank(data['columns'], candidate_stats({**data, 'summary': [{**item, 'min': item.get('min')} for item in data['summary']]}), 20,
                  AnalysisConfig(method='poisson_regression', target='count'))
    assert result['selected'] == ['x']


def test_poisson_recommendation_respects_count_domain_and_training_capacity():
    data = profile(rows=12)
    data['columns'] = [*[{**data['columns'][0], 'name': f'x{i}'} for i in range(5)], data['columns'][1]]
    data['summary'] = [*[{**data['summary'][0], 'column': f'x{i}'} for i in range(5)], data['summary'][1]]
    config = AnalysisConfig(method='poisson_regression', target='count', algorithm_parameters={'test_size': .5})
    result = rank(data['columns'], candidate_stats(data), 12, config)
    assert len(result['selected']) == 4  # Six training rows need > d + intercept.
    assert result['maximum_features'] == 4
    data['summary'][-1].update(min=0, max=0)
    rejected = rank(data['columns'], candidate_stats(data), 12, config)
    assert rejected['selected'] == []
    assert 'count_target_required' in rejected['candidates'][0]['reasons']


@pytest.mark.parametrize('method', ['binomial_test', 'chi_square_gof', 'sign_test'])
def test_persisted_foundation_recommendations_do_not_add_a_source_scan(tmp_path, monkeypatch, method):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    data = storage.save('foundations', pd.DataFrame({'x': range(20), 'count': [3] * 20, 'state': ['yes'] * 20}))
    def fail(*args, **kwargs):
        pytest.fail('Complete persisted metadata must not trigger a new source scan')
    monkeypatch.setattr(engine, 'session', fail)
    config = AnalysisConfig(method=method)
    result = recommend(data['id'], config)
    assert result['selected']
    assert result['statistics_source'] == 'persisted_dataset_version'


def test_poisson_recommendation_reuses_bounded_rank_screening_without_changing_request(tmp_path, monkeypatch):
    from contextlib import contextmanager
    import numpy as np
    from app.features.analytics.preflight import check

    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(24)
    rows = 2400
    data = storage.save('count rank', pd.DataFrame({
        'order': np.arange(rows), 'customer_id': np.arange(rows) * 2 + 7,
        'independent': rng.normal(size=rows), 'counts': rng.poisson(3, rows),
    }))
    config = AnalysisConfig(method='poisson_regression', target='counts', features=['order', 'customer_id'])
    before = config.model_dump()
    sessions = []
    original = engine.session

    @contextmanager
    def observed_session(*args, **kwargs):
        sessions.append(True)
        with original(*args, **kwargs) as connection:
            yield connection

    monkeypatch.setattr(engine, 'session', observed_session)
    available = evaluate(storage.get(data['id']), config)
    assert sessions == []  # Picker availability remains strictly metadata-only.
    assert available['methods']['poisson_regression']['status'] != 'unavailable'
    result = recommend(data['id'], config)
    assert len(sessions) == 1  # Only the existing bounded joint-rank pass.
    assert config.model_dump() == before
    assert result['selected'] and 'counts' not in result['selected']
    assert not {'order', 'customer_id'} <= set(result['selected'])
    receipt = result['joint_screening']
    assert receipt['rows'] <= receipt['row_limit'] == 2000
    assert receipt['candidate_columns'] <= 60
    assert receipt['seed'] == 42
    assert {'order', 'customer_id'} & set(receipt['skipped_columns'])
    assert 'final preflight remains required' in result['basis']
    checked = check(data['id'], config.model_copy(update={'features': result['selected']}))
    assert checked['valid'], checked['errors']
