import json
import time

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app import analysis_runs, jobs, sql_analysis, storage
from app.analysis import AnalysisConfig, run
from app.features.analytics.preflight import check
from app.features.analytics.scope import automatic_strategy
from app.features.datasets.api import analysis, validate_analysis


def _config(**changes):
    return {'method': 'mutual_information', 'target': 'Y "outcome"',
            'algorithm_parameters': {'predictor_scope': 'all_numeric'}, **changes}


def test_wide_mutual_information_keeps_late_features_in_saved_result(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(81)
    target = rng.normal(size=96)
    data = {f'x{i:04d}': rng.normal(size=96) for i in range(1_003)}
    data['x0000'][48:] = np.nan
    data['x0001'][:48] = np.nan
    data['constant'] = 3.
    data['text'] = 'ignored'
    data['Y "outcome"'] = target
    data['late "signal"'] = -2 * target + 3
    dataset = storage.save('Wide numeric source', pd.DataFrame(data))['id']
    checked = validate_analysis(dataset, _config())
    assert checked['valid'], checked
    submission = analysis(dataset, AnalysisConfig(**_config()), background=True)
    assert submission.status_code == 202
    job_id = json.loads(submission.body)['id']
    deadline = time.monotonic() + 30
    job = jobs.get(job_id)
    while job['status'] in {'queued', 'running'} and time.monotonic() < deadline:
        time.sleep(.05)
        job = jobs.get(job_id)
    assert job['status'] == 'succeeded', job
    result = analysis_runs.get(job_id)['result']
    rows = result['tables'][0]['rows']
    assert len(rows) == 1_005
    assert rows[0]['feature'] == 'late "signal"'
    assert rows[0]['fitted_rows'] == 96
    by_name = {row['feature']: row for row in rows}
    assert by_name['x0000']['fitted_rows'] == by_name['x0001']['fitted_rows'] == 48
    assert by_name['constant']['status'] == 'Constant predictor'
    assert by_name['constant']['mutual_information'] is None
    assert 'text' not in by_name and 'Y "outcome"' not in by_name
    assert result['parameters']['features'] == []
    assert result['used_rows'] is None and result['dropped_rows'] is None
    assert len(result['plot']['data']) == 40


def test_sampled_pairwise_mutual_information_is_seeded_and_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(242)
    target = rng.normal(size=200)
    first = target.copy()
    first[:100] = np.nan
    second = target * -2
    second[100:] = np.inf
    data = {f'x{i:02d}': rng.normal(size=200) for i in range(33)}
    data.update({'last A': first, 'last B': second, 'Y "outcome"': target})
    frame = pd.DataFrame(data)
    config = AnalysisConfig(**_config(execution_mode='sample', sample_size=50))
    result = run(frame, config)
    rows = result['tables'][0]['rows']
    scores = {row['feature']: row for row in rows}
    assert result['sampled'] and result['automatic_selection']['limit'] == 50
    assert result['automatic_selection']['seed'] == 42
    assert all(row['fitted_rows'] == 50 for row in rows)
    assert scores['last A']['eligible_rows'] == scores['last B']['eligible_rows'] == 100
    assert scores['last A']['mutual_information'] > 1.5
    assert scores['last B']['mutual_information'] > 1.5
    assert run(frame, config)['tables'][0]['rows'] == rows


@pytest.mark.parametrize('mode', ['exact', 'sample'])
def test_manual_wide_mutual_information_uses_only_selected_columns(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(532)
    target = rng.normal(size=120)
    data = {f'x{i:02d}': rng.normal(size=120) for i in range(35)}
    data['x00'][60:] = np.nan
    data['x34'][:60] = np.nan
    data['x17'][:] = 3
    data['Y "outcome"'] = target
    data['unselected signal'] = target.copy()
    frame = pd.DataFrame(data)
    names = [f'x{i:02d}' for i in range(28)] + ['x32', 'x33', 'x34']
    spec = AnalysisConfig(**_config(features=names, algorithm_parameters={}, execution_mode=mode, sample_size=40))
    dataset = storage.save('Manual wide screen', frame)['id']

    checked = check(dataset, spec)
    assert checked['valid'] and checked['feature_policy']['maximum'] is None
    assert checked['automatic_selection']['strategy'] == automatic_strategy(spec) == 'per_column'
    for result in [run(frame, spec), sql_analysis.run(dataset, spec)]:
        assert result['parameters']['features'] == names
        assert result['parameters']['algorithm_parameters']['predictor_scope'] == 'selected'
        scores = {row['feature']: row for row in result['tables'][0]['rows']}
        assert set(scores) == set(names)
        assert scores['x00']['fitted_rows'] == scores['x34']['fitted_rows'] == (60 if mode == 'exact' else 40)
        assert scores['x17']['status'] == 'Constant predictor'
        assert result['used_rows'] is None and result['dropped_rows'] is None

    for invalid_names in [names + [names[0]], names + ['unknown predictor'], names + [spec.target]]:
        invalid = spec.model_copy(update={'features': invalid_names})
        assert not check(dataset, invalid)['valid']
        with pytest.raises(HTTPException) as exc:
            sql_analysis.run(dataset, invalid)
        assert exc.value.status_code == 422
    conflicting = spec.model_copy(update={'algorithm_parameters': {'predictor_scope': 'all_numeric'}})
    assert not check(dataset, conflicting)['valid']


def test_legacy_mutual_information_keeps_shared_complete_cohort(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(711)
    frame = pd.DataFrame({f'x{i:02d}': rng.normal(size=64) for i in range(30)})
    names = frame.columns.tolist()
    frame.loc[:7, 'x00'] = np.nan
    frame.loc[8:15, 'x29'] = np.nan
    frame['Y "outcome"'] = rng.normal(size=64)
    spec = AnalysisConfig(**_config(features=names, algorithm_parameters={}, execution_mode='exact'))
    dataset = storage.save('Legacy manual screen', frame)['id']

    checked = check(dataset, spec)
    assert checked['valid'] and checked['valid_rows'] == 48
    assert automatic_strategy(spec) == 'uniform'
    for result in [run(frame, spec), sql_analysis.run(dataset, spec)]:
        assert result['used_rows'] == 48
        assert result['automatic_selection']['strategy'] == 'valid_only'
        assert result['tables'][0]['columns'] == ['feature', 'mutual_information']
        assert {row['feature'] for row in result['tables'][0]['rows']} == set(names)
