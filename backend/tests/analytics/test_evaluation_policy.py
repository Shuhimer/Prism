"""Evaluation assumptions agree before submission and during execution."""
import math
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import train_test_split
from app import analysis, storage, sql_analysis, engine
from app.analysis import AnalysisConfig
from app.features.analytics.evaluation import RANDOM_SPLIT_METHODS, UNKNOWN_WARNING
from app.features.analytics.preflight import check


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'evaluation.sqlite3')
    rng = np.random.default_rng(19)
    frame = pd.DataFrame({'x': rng.normal(size=160), 'y': rng.normal(size=160),
                          'class': ['a', 'b'] * 80})
    return storage.save('Evaluation', frame), frame


@pytest.mark.parametrize('method', sorted(RANDOM_SPLIT_METHODS))
@pytest.mark.parametrize('unit', ['time', 'grouped'])
def test_dependent_observations_blocked_in_preflight_and_execution(dataset, method, unit):
    saved, frame = dataset
    request = AnalysisConfig(method=method, features=['x'], target='y', observation_unit=unit)
    preflight = check(saved['id'], request)
    assert not preflight['valid']
    assert 'Random holdout is not supported' in preflight['errors'][0]
    for execute in [lambda: analysis.run(frame, request), lambda: sql_analysis.run(saved['id'], request)]:
        with pytest.raises(HTTPException, match='Random holdout is not supported') as error:
            execute()
        assert error.value.status_code == 422


@pytest.mark.parametrize('method,target', [('regression', 'y'), ('ridge', 'y'), ('logistic_classification', 'class')])
def test_unknown_compatible_and_warning_is_retained_in_results(dataset, method, target):
    saved, frame = dataset
    request = AnalysisConfig(method=method, features=['x'], target=target)
    validation = check(saved['id'], request)
    assert validation['valid'], validation
    assert UNKNOWN_WARNING in validation['warnings']
    result = sql_analysis.run(saved['id'], request)
    assert UNKNOWN_WARNING in result['notes']
    evaluation = result['evaluation']
    assert evaluation['assumption_status'] == 'unverified_assumptions'
    assert evaluation['evaluation_kind'] == 'holdout'
    assert evaluation['physical_version_id'] == result['provenance']['physical_version_id']
    assert evaluation['train_rows'] + evaluation['test_rows'] == 160


def test_frame_regression_uses_requested_split_and_reports_training_only(dataset):
    _, frame = dataset
    request = AnalysisConfig(method='regression', features=['x'], target='y',
                             observation_unit='independent', hyperparameters={'test_size': .4, 'seed': 7})
    result = analysis.run(frame, request)
    xt, xv, yt, yv = train_test_split(frame[['x']], frame.y, test_size=.4, random_state=7)
    expected = math.sqrt(mean_squared_error(yv, LinearRegression().fit(xt, yt).predict(xv)))
    assert result['metrics'][1]['value'] == pytest.approx(expected)
    assert result['evaluation']['test_rows'] == 64
    assert result['evaluation']['seed'] == 7
    small = analysis.run(frame.iloc[:12], request)
    assert small['evaluation']['evaluation_kind'] == 'training'
    assert small['evaluation']['split'] == 'resubstitution'
    assert small['evaluation']['actual_test_fraction'] is None
    assert small['evaluation']['train_rows'] == small['evaluation']['test_rows'] == 12


def test_streamed_regression_split_settings_and_version_receipt(dataset):
    saved, _ = dataset
    request = AnalysisConfig(method='regression', features=['x'], target='y',
                             observation_unit='independent', hyperparameters={'test_size': .4, 'seed': 7})
    result = sql_analysis.run(saved['id'], request)
    with engine.session() as conn:
        expected = conn.execute(f'SELECT count(*) FROM ({engine.source(saved["id"])}) WHERE hash(7,{engine.finite("x")},{engine.finite("y")})%1000000<400000').fetchone()[0]
    receipt = result['evaluation']
    assert receipt['test_rows'] == expected
    assert receipt['requested_test_fraction'] == .4
    assert receipt['actual_test_fraction'] == expected / 160
    assert receipt['seed'] == 7
    assert receipt['assumption_status'] == 'declared_independent'
    assert result['engine'] == 'duckdb'
    repeated = sql_analysis.run(saved['id'], request)
    assert repeated['evaluation']['evaluation_id'] != receipt['evaluation_id']
    assert {k:v for k,v in repeated['evaluation'].items() if k!='evaluation_id'} == {k:v for k,v in receipt.items() if k!='evaluation_id'}
    assert repeated['metrics'] == result['metrics']
    changed = sql_analysis.run(saved['id'], request.model_copy(update={'hyperparameters': request.hyperparameters.model_copy(update={'seed': 11})}))
    assert changed['metrics'] != result['metrics']


def test_streamed_small_population_is_not_reported_as_holdout(dataset):
    _, frame = dataset
    saved = storage.save('Small', frame.iloc[:12])
    result = sql_analysis.run(saved['id'], AnalysisConfig(method='regression', features=['x'], target='y'))
    assert result['evaluation']['evaluation_kind'] == 'training'
    assert result['evaluation']['test_rows'] == 12
    assert result['evaluation']['actual_test_fraction'] is None


def test_comparison_retains_population_evidence_and_honors_split(dataset):
    _, frame = dataset
    result = analysis.run(frame, AnalysisConfig(method='regression_compare', features=['x'], target='y',
        observation_unit='independent', hyperparameters={'test_size': .4, 'seed': 7}))
    assert result['evaluation']['test_rows'] == 64
    assert result['evaluation']['seed'] == 7
    assert result['evaluation']['population_sha256']
    assert not set(result['evaluation']['train_positions']) & set(result['evaluation']['test_positions'])


def test_forecast_records_actual_chronological_windows():
    frame = pd.DataFrame({'order': np.arange(80), 'x': np.arange(80, dtype=float)})
    result = analysis.run(frame, AnalysisConfig(method='autoregression', features=['x'], order_column='order',
        observation_unit='time', hyperparameters={'lags': 3, 'test_size': .4}))
    receipt = result['evaluation']
    assert receipt['split'] == 'chronological_one_step'
    assert receipt['seed'] is None
    assert int(receipt['training_window_end']) < int(receipt['test_window_start'])
    assert receipt['train_rows'] + receipt['test_rows'] == 77


def test_cox_fit_does_not_claim_out_of_sample_validation():
    rng = np.random.default_rng(3)
    x = rng.normal(size=100)
    frame = pd.DataFrame({'x': x, 'duration': rng.exponential(np.exp(-x)), 'event': np.ones(100)})
    result = analysis.run(frame, AnalysisConfig(method='cox_ph', features=['x'], target='duration',
                                               event_column='event', alpha=.1))
    assert result['evaluation']['evaluation_kind'] == 'fitted_without_validation'
    assert result['evaluation']['test_rows'] == 0
    assert result['evaluation']['actual_test_fraction'] is None


def test_shared_evaluation_never_exposes_rows_internal_ids_or_fitted_state():
    from app.features.analytics.evaluation import public_evaluation
    raw = {'schema_version': 2, 'evaluation_kind': 'holdout', 'seed': 0, 'train_rows': 10,
           'test_rows': 5, 'train_positions': [1, 2], 'dataset_pins': {'secret': 'version'},
           'physical_version_id': 'secret', 'scaler_train_means': {'OLS': [12]},
           'reason': 'private detail', 'requested_test_fraction': .3}
    public = public_evaluation(raw)
    assert public == {'schema_version': 2, 'evaluation_kind': 'holdout', 'seed': 0,
                      'train_rows': 10, 'test_rows': 5, 'requested_test_fraction': .3}
    assert public_evaluation(None) is None


def test_shared_analysis_endpoint_preserves_only_public_evaluation(monkeypatch):
    from contextlib import nullcontext
    from app.cluster import shared_boards
    source = {'method': 'regression', 'dataset_id': 'dataset', 'source_rows': 20,
              'used_rows': 20, 'dropped_rows': 0, 'metrics': [{'label': 'RMSE', 'value': 1}],
              'tables': [], 'notes': [], 'evaluation': {'evaluation_kind': 'holdout',
                  'train_rows': 15, 'test_rows': 5, 'seed': 0, 'physical_version_id': 'private-version',
                  'train_positions': [1, 2, 3], 'dataset_pins': {'private-dataset': 'v1'}}}
    monkeypatch.setattr(shared_boards, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared_boards.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared_boards, 'access', lambda *args, **kwargs: {'owner_subject': 'owner', 'workspace': 'workspace'})
    monkeypatch.setattr(shared_boards, 'widget_from', lambda *args: {'runId': 'run', 'datasetId': 'dataset'})
    monkeypatch.setattr(shared_boards, 'scope', lambda *args: nullcontext())
    monkeypatch.setattr(shared_boards.repository, 'get', lambda *args, **kwargs: {
        'kind': 'analysis', 'status': 'succeeded', 'created_at': '2026-11-06T00:00:00Z',
        'result': {'analysis': source}})
    result = shared_boards.analysis('grant', 'widget')['result']
    assert result['evaluation'] == {'evaluation_kind': 'holdout', 'train_rows': 15, 'test_rows': 5, 'seed': 0}
    assert 'dataset_id' not in result and 'provenance' not in result
