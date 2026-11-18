"""Small end-to-end numerical checks for the added classical analytics."""
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from typing import get_args

from app.analysis import AnalysisConfig
from app.features.analytics.additional.catalog import METHODS
from app.features.analytics.additional.handler import run_frame
from app.features.analytics.additional.handler import preflight, run_sql
from app.features.analytics.additional.sampling import profile_frame
from app import engine as e
from app.features.analytics.catalog import catalog as analytics_catalog
from app.features.analytics.approved_evidence import existing_tables
from app.features.analytics.additional.contracts import parameters
from app.features.analytics.additional.supervised import estimator
from app.features.analytics.classifier_orientation import normalize_labels
from app.features.analytics.simulation import predict as predict_scenario
from app.features.analytics.stable_coordinates import StableStandardScaler


@pytest.fixture(scope='module')
def frame():
    rng = np.random.default_rng(714)
    n = 64
    x = np.linspace(-2, 2, n)
    z = np.sin(np.arange(n) * .37) + np.arange(n) / n
    return pd.DataFrame({
        'x': x, 'z': z, 'y': 2 + 1.5*x - .3*z + rng.normal(0, .12, n),
        'class': np.where(x > 0, 'high', 'low'),
        'class3': np.where(x < -2/3, 'low', np.where(x > 2/3, 'high', 'middle')),
        'group': np.tile(['a', 'b', 'c', 'd'], n // 4),
        'order': np.arange(n, dtype=float),
        'forecast_value': np.sin(np.arange(n) * .15) + .01*np.arange(n),
        'forecast_date': pd.date_range('2022-01-01', periods=n, freq='D'),
        'garch_value': rng.normal(0, .02, n),
        'a': np.resize([1, 1, 0, 0], n),
        'b': np.resize([1, 0, 1, 0], n),
        'c': np.resize([1, 0, 0, 1], n),
    })


def request(method):
    spec = METHODS[method]
    family = spec['family']
    features = ['x']
    target = ''
    group = ''
    order_column = ''
    objective = {}
    integers = []
    params = {}
    if family in {'classification', 'regression', 'feature_selection', 'mixed'}:
        target = 'class' if family == 'classification' else 'y'
    if method == 'poisson_regression':
        target = 'a'
    if family == 'mixed':
        group = 'group'
    if family == 'optimization':
        features = ['x', 'z']
        # Replaced below with well-scaled constraint coefficients.
        objective = {'x': 1., 'z': 1.}
        integers = ['x'] if method == 'mixed_integer_programming' else []
    if family == 'association':
        features = ['a', 'b', 'c']
    if family == 'forecast':
        features = ['forecast_value']
        order_column = 'order'
        params.update(horizon=2, holdout_fraction=.2, window_rows=64, max_iter=60)
        if method == 'sarima':
            params.update(p=1, q=0, P=0, Q=0, period=4)
        if method == 'holt_winters':
            params.update(trend='add', seasonal='none', period=4)
        if method == 'garch':
            features = ['garch_value']
            params['max_iter'] = 300
        if method == 'prophet':
            order_column = 'forecast_date'
            params.update(changepoints=4, weekly=False, yearly=False, daily=False)
    if method in {'dagostino_normality', 'anderson_normality', 'bayesian_mean', 'bartlett'}:
        features = ['y']
    if method == 'bartlett':
        group = 'group'
    # Keep nonlinear optimizers fast while exercising their real fit path.
    if method in {'xgboost_classification','lightgbm_classification','catboost_classification',
                  'xgboost_regression','lightgbm_regression','catboost_regression'}:
        params['iterations'] = 10
    if method == 'tsne':
        params.update(perplexity=5, max_iter=250)
    if method == 'umap':
        params['neighbors'] = 5
    if method == 'spectral_clustering':
        params['neighbors'] = 5
    if method == 'fast_ica':
        features = ['x', 'z']
    if method in {'kernel_pca','truncated_svd','nmf'}:
        features = ['x', 'z']
        if method == 'nmf':
            # NMF's nonnegative input constraint is checked separately below.
            features = ['pos_x', 'pos_z']
    if method == 'mixed_integer_programming':
        # A separate constraint fixture is used by the test call below.
        pass
    return AnalysisConfig(method=method, features=features, target=target, group=group,
                          order_column=order_column, execution_mode='exact',
                          algorithm_parameters=params, objective=objective,
                          integer_features=integers)


def example(method, frame):
    data = frame.copy()
    req = request(method)
    if method in {'linear_programming', 'mixed_integer_programming'}:
        data = pd.DataFrame({'x': [1., 0., 1.], 'z': [0., 1., 1.], 'rhs': [3., 4., 10.], 'relation': '<='})
        req = req.model_copy(update={'target': 'rhs', 'group': 'relation',
                                     'algorithm_parameters': {'direction': 'maximize'}})
    elif method == 'nmf':
        data['pos_x'] = data['x'] + 3
        data['pos_z'] = data['z'] + 3
    elif method == 'prophet':
        req = req.model_copy(update={'order_column': 'forecast_date'})
    return data, req


METHODS_TO_RUN = tuple(METHODS)


@pytest.mark.parametrize('method', METHODS_TO_RUN)
def test_every_additional_method_executes(frame, method):
    data, req = example(method, frame)
    result = run_frame(data, req)
    assert result['method'] == method
    assert result['used_rows'] > 0
    assert isinstance(result['metrics'], list)


@pytest.mark.parametrize('method', ['dagostino_normality', 'anderson_normality'])
def test_normality_statistics_match_scipy(frame, method):
    result = run_frame(frame, request(method))
    values = frame['y'].to_numpy()
    if method == 'dagostino_normality':
        expected = stats.normaltest(values)
        assert result['metrics'][0]['value'] == pytest.approx(expected.statistic)
        assert result['metrics'][1]['value'] == pytest.approx(expected.pvalue)
    else:
        expected = stats.anderson(values, dist='norm')
        assert result['metrics'][0]['value'] == pytest.approx(expected.statistic)


def test_bayesian_mean_reports_ordered_posterior_interval(frame):
    result = run_frame(frame, request('bayesian_mean'))
    row = result['tables'][0]['rows'][0]
    assert row['credible_lower'] < row['posterior_mean'] < row['credible_upper']


@pytest.mark.parametrize('method', ['linear_programming', 'mixed_integer_programming'])
def test_optimization_finds_feasible_optimum(method):
    data = pd.DataFrame({'x': [1., 0., 1.], 'z': [0., 1., 1.], 'rhs': [3., 4., 10.], 'relation': '<='})
    req = request(method).model_copy(update={'target': 'rhs', 'group': 'relation',
        'algorithm_parameters': {'direction': 'maximize'}})
    result = run_frame(data, req)
    metrics = {row['label']: row['value'] for row in result['metrics']}
    assert metrics['Proven optimal'] is True
    solution = {row['variable']: row['solution'] for row in result['tables'][0]['rows']}
    assert solution['x'] == pytest.approx(3)
    assert solution['z'] == pytest.approx(4)


def test_fpgrowth_recovers_known_support(frame):
    result = run_frame(frame, request('fpgrowth'))
    itemsets = {row['items']: row['count'] for row in result['tables'][1]['rows']}
    assert itemsets['a & b'] == 16


@pytest.mark.parametrize('method', ['fpgrowth', 'eclat'])
def test_vertical_and_tree_pattern_algorithms_recover_same_itemset(frame, method):
    result = run_frame(frame, request(method))
    itemsets = {row['items']: row['count'] for row in result['tables'][1]['rows']}
    assert itemsets['a & b'] == 16


@pytest.mark.parametrize('distribution', ['normal', 'gamma', 'weibull'])
def test_distribution_fit_reports_finite_parameters_without_invalid_ks_pvalue(frame, distribution):
    data = frame.copy()
    data['positive'] = np.exp(np.linspace(-1, 1, len(data)))
    req = AnalysisConfig(method='distribution_fit', features=['positive'], execution_mode='exact',
                         algorithm_parameters={'distribution': distribution})
    result = run_frame(data, req)
    assert {row['parameter'] for row in result['tables'][0]['rows']} >= {'location', 'scale'}
    assert all(np.isfinite(row['value']) for row in result['tables'][0]['rows'])
    assert any('no p-value' in metric['label'].lower() for metric in result['metrics'])
    assert not any(metric['label'].lower() == 'p-value' for metric in result['metrics'])


def test_mutual_information_is_invariant_to_extreme_finite_target_units(frame):
    baseline = frame.copy()
    baseline['target_units'] = baseline['y']
    rescaled = frame.copy()
    rescaled['target_units'] = rescaled['y'] * 1e200
    req = AnalysisConfig(method='mutual_information', features=['x', 'z'], target='target_units',
                         execution_mode='exact')
    reference = run_frame(baseline, req)
    large_units = run_frame(rescaled, req)
    values = lambda result: {row['feature']: row['mutual_information'] for row in result['tables'][0]['rows']}
    for feature, score in values(reference).items():
        assert values(large_units)[feature] == pytest.approx(score, rel=1e-10, abs=1e-12)


def test_birch_exact_cohort_rejects_over_cap_and_auto_preflight_caps(frame):
    size = METHODS['birch']['max_rows'] + 1
    data = pd.DataFrame({'x': np.sin(np.arange(size) * .013), 'z': np.cos(np.arange(size) * .017)})
    req = request('birch')
    with e.session() as connection:
        profile = profile_frame(data, connection)
        auto = preflight(connection, 'SELECT * FROM additional_analysis_input',
                         req.model_copy(update={'execution_mode': 'auto'}), profile)
        exact = preflight(connection, 'SELECT * FROM additional_analysis_input', req, profile)
    assert auto['valid']
    assert auto['automatic_selection']['selected_rows'] == METHODS['birch']['max_rows']
    assert not exact['valid']
    assert 'Exact fitting supports at most 2,000 complete observations' in exact['errors'][0]


@pytest.mark.parametrize('start', ['1699-12-31', '2250-01-01'])
def test_prophet_preflight_rejects_source_or_future_dates_outside_supported_range(frame, start):
    data = frame.copy()
    data['forecast_date'] = pd.date_range(start, periods=len(data), freq='D')
    req = request('prophet')
    with e.session() as connection:
        profile = profile_frame(data, connection)
        checked = preflight(connection, 'SELECT * FROM additional_analysis_input', req, profile)
    assert not checked['valid']
    assert 'Prophet dates must lie between 1700 and 2250' in checked['errors'][0]


def test_forecasts_keep_ordered_future_steps(frame):
    data = frame.copy()
    for method in ('arima', 'sarima', 'holt_winters', 'ets', 'garch', 'prophet'):
        req = request(method)
        if method == 'garch':
            req = req.model_copy(update={'features': ['garch_value']})
        result = run_frame(data, req)
        rows = result['tables'][0]['rows']
        assert [row['step'] for row in rows] == [1, 2]
        if method == 'prophet':
            assert pd.Timestamp(rows[0]['order']) > pd.Timestamp(frame['forecast_date'].iloc[-1]).tz_localize('UTC')
        else:
            assert float(rows[0]['order']) > frame['order'].iloc[-1]


def test_invalid_roles_and_algorithm_controls_are_rejected(frame):
    with pytest.raises(HTTPException, match='numeric measurement columns'):
        run_frame(frame, AnalysisConfig(method='robust_zscore', features=['class'], execution_mode='exact'))
    with pytest.raises(HTTPException, match='Unsupported algorithm parameters'):
        run_frame(frame, AnalysisConfig(method='robust_zscore', features=['x'], execution_mode='exact',
                                       algorithm_parameters={'mystery': 3}))
    with pytest.raises(HTTPException, match='ordered window'):
        run_frame(frame, AnalysisConfig(method='arima', features=['forecast_value'], order_column='order',
                                       execution_mode='sample'))
    with pytest.raises(HTTPException, match='at least one integer variable'):
        data = pd.DataFrame({'x': [1., 0., 1.], 'rhs': [3., 4., 10.]})
        req = AnalysisConfig(method='mixed_integer_programming', features=['x'], target='rhs', objective={'x': 1.},
                             execution_mode='exact')
        run_frame(data, req)


def test_catalog_and_analysis_schema_register_each_new_method_once():
    assert METHODS['poisson_regression']['family'] == 'regression'
    literals = get_args(AnalysisConfig.model_fields['method'].annotation)
    assert all(literals.count(method) == 1 for method in METHODS)
    public = analytics_catalog()
    assert set(METHODS) == set(public['additional_methods'])
    assert all(method in public['input_roles'] for method in METHODS)


@pytest.mark.parametrize('method', METHODS_TO_RUN)
def test_all_additional_methods_pass_preflight(frame, method):
    data, req = example(method, frame)
    with e.session() as connection:
        profile = profile_frame(data, connection)
        checked = preflight(connection, 'SELECT * FROM additional_analysis_input', req, profile)
    assert checked['valid'], (method, checked.get('errors'))


@pytest.mark.parametrize('method', ['decision_tree_classification', 'bayesian_ridge', 'minibatch_kmeans',
                                    'robust_zscore', 'bartlett', 'bayesian_mean', 'fpgrowth',
                                    'linear_programming', 'arima', 'mixed_effects', 'distribution_fit',
                                    'gam', 'eclat', 'ets', 'garch', 'prophet'])
def test_sql_and_frame_execution_agree_on_same_source(frame, method):
    data, req = example(method, frame)
    expected = run_frame(data, req)
    with e.session() as connection:
        profile = profile_frame(data, connection)
        actual = run_sql(connection, 'SELECT * FROM additional_analysis_input', req, profile)
    assert actual['used_rows'] == expected['used_rows']
    left = [(row['label'], row['value']) for row in actual['metrics']]
    right = [(row['label'], row['value']) for row in expected['metrics']]
    assert [label for label, _ in left] == [label for label, _ in right]
    for (_, value), (_, expected_value) in zip(left, right):
        if isinstance(value, (float, int)) and isinstance(expected_value, (float, int)):
            assert value == pytest.approx(expected_value, rel=1e-6, abs=1e-7)
        else:
            assert value == expected_value


CLASSIFIER_METHODS = tuple(method for method, spec in METHODS.items() if spec['family'] == 'classification')
# Poisson's GLM log-link and codec have a dedicated reference test, rather than
# the sklearn estimator pipeline used for these continuous-target regressors.
REGRESSION_METHODS = tuple(method for method, spec in METHODS.items() if spec['family'] == 'regression' and method != 'poisson_regression')


@pytest.mark.parametrize('method', CLASSIFIER_METHODS)
@pytest.mark.parametrize('target', ['class', 'class3'])
def test_classifier_scenario_codec_matches_refit_pipeline(frame, method, target):
    req = request(method).model_copy(update={'target': target})
    result = run_frame(frame, req)
    state = result.get('simulation')
    assert state, f'{method} produced no safe scenario state'
    p = parameters(req)
    labels = normalize_labels(frame[target])
    train, _ = train_test_split(np.arange(len(frame)), test_size=p['test_size'],
                                random_state=p['seed'], stratify=labels)
    expected = Pipeline([('scale', StableStandardScaler()), ('model', estimator(method, p))])
    expected.fit(frame[req.features].iloc[train], labels.iloc[train])
    probes = frame[req.features].iloc[[0, 17, 31, 63]].to_numpy(dtype=float)
    for row in probes:
        native = predict_scenario(state, row)
        assert native['prediction'] == str(np.asarray(expected.predict(row.reshape(1, -1))).reshape(-1)[0])
        expected_probability = np.asarray(expected.predict_proba(row.reshape(1, -1))).reshape(-1)
        for label, probability in zip(expected.classes_, expected_probability):
            # The safe SVC codec replays libsvm pairwise calibration with
            # floating arithmetic; probabilities are approximate to 1e-4.
            assert native['probabilities'][str(label)] == pytest.approx(probability, abs=1e-4)


@pytest.mark.parametrize('method', REGRESSION_METHODS)
def test_regression_scenario_codec_matches_refit_pipeline(frame, method):
    req = request(method)
    result = run_frame(frame, req)
    state = result.get('simulation')
    assert state, f'{method} produced no safe scenario state'
    p = parameters(req)
    train, _ = train_test_split(np.arange(len(frame)), test_size=p['test_size'], random_state=p['seed'])
    expected = Pipeline([('scale', StableStandardScaler()), ('model', estimator(method, p))])
    expected.fit(frame[req.features].iloc[train], frame[req.target].iloc[train])
    probes = frame[req.features].iloc[[0, 17, 31, 63]].to_numpy(dtype=float)
    for row in probes:
        native = predict_scenario(state, row)
        assert native['prediction'] == pytest.approx(float(expected.predict(row.reshape(1, -1))[0]), abs=2e-5)


def test_gam_scenario_clamps_extrapolation_like_spline_pipeline(frame):
    req = request('gam')
    result = run_frame(frame, req)
    state = result['simulation']
    p = parameters(req)
    train, _ = train_test_split(np.arange(len(frame)), test_size=p['test_size'], random_state=p['seed'])
    expected = Pipeline([('scale', StableStandardScaler()), ('model', estimator('gam', p))])
    expected.fit(frame[req.features].iloc[train], frame[req.target].iloc[train])
    for row in (np.array([-5.]), np.array([5.])):
        native = predict_scenario(state, row)
        assert native['prediction'] == pytest.approx(float(expected.predict(row.reshape(1, -1))[0]), abs=2e-5)


def test_shared_evidence_omits_holdout_prediction_and_anomaly_rows(frame):
    regression = run_frame(frame, request('bayesian_ridge'))
    assert all(table['title'] != 'Bayesian predictive uncertainty (holdout)' for table in existing_tables(regression)[0])
    anomaly = run_frame(frame, request('robust_zscore'))
    tables, _ = existing_tables(anomaly)
    assert tables == []
