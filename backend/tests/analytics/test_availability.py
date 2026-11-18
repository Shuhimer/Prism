"""Metadata gates reject only provably impossible inputs, without scanning rows."""
from copy import deepcopy

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import engine, execution, storage
from app.analysis import AnalysisConfig
from app.features.analytics.availability import evaluate, availability
from app.features.analytics.methodology import CATEGORIES
from app.features.datasets import statistics


def profile(rows=100, *, width=3):
    names = [f'x{i}' for i in range(width)]
    return {'id': 'dataset', 'rows': rows, 'statistics_version': 1,
        'columns': [{'name': name, 'dtype': 'DOUBLE', 'numeric': True, 'missing': 0,
                     'unique': rows, 'unique_approximate': False} for name in names],
        'summary': [{'column': name, 'count': rows, 'min': 0, 'max': max(0, rows - 1),
                     'unique_finite': rows, 'unique_approximate': False} for name in names]}


def column_status(result, role, name):
    return result['roles'][role][name]['status']


def test_all_methods_and_only_selected_role_matrix_are_returned_for_wide_schema():
    data = profile(width=300)
    result = evaluate(data, AnalysisConfig(method='regression', features=['x0'], target='x1'))
    assert len(result['methods']) == sum(len(category['methods']) for category in CATEGORIES)
    assert set(result['methods']) == {method for category in CATEGORIES for method in category['methods']}
    assert set(result['roles']) == {'features', 'target'}
    assert len(result['roles']['features']) == 300
    assert result['methods']['regression']['status'] == 'eligible'
    assert result['config_issues'] == []
    assert evaluate(data)['roles'] == {}


@pytest.mark.parametrize('method', ['regression', 'ridge', 'normality', 'dagostino_normality', 'arima'])
def test_structural_row_floor_is_shared_with_all_methods(method):
    data = profile(rows=1)
    assert evaluate(data)['methods'][method]['status'] == 'unavailable'


def test_missing_statistics_do_not_trigger_a_gate_or_require_computation():
    data = profile()
    data.pop('statistics_version')
    data.pop('summary')
    result = evaluate(data, AnalysisConfig(method='normality'))
    assert result['methods']['normality']['status'] == 'unknown'
    assert column_status(result, 'features', 'x0') == 'unknown'
    assert result['metadata_status'] == 'unknown'
    assert evaluate({'id': 'legacy', 'rows': 100})['methods']['regression']['status'] == 'unknown'


def test_empty_descriptive_columns_and_welch_summaries_stay_selectable():
    data = profile()
    data['summary'][0].update(count=0, min=None, max=None, unique_finite=0)
    descriptive = evaluate(data, AnalysisConfig(method='descriptive', features=['x0']))
    welch = evaluate(data, AnalysisConfig(method='welch_anova', features=['x0'], group='x1'))
    assert column_status(descriptive, 'features', 'x0') == 'eligible'
    assert column_status(welch, 'features', 'x0') == 'eligible'
    assert descriptive['config_issues'] == welch['config_issues'] == []


def test_finite_counts_not_displayed_raw_count_gate_numeric_inputs():
    data = profile()
    data['summary'][0].update(count=2)
    result = evaluate(data, AnalysisConfig(method='normality', features=['x0']))
    assert column_status(result, 'features', 'x0') == 'unavailable'
    assert result['roles']['features']['x0']['valid_rows_upper_bound'] == 2


def test_constant_predictors_and_paired_columns_are_not_blanket_rejected():
    data = profile()
    data['summary'][0].update(min=1, max=1, unique_finite=1)
    data['columns'][0]['unique'] = 1
    assert column_status(evaluate(data, AnalysisConfig(method='regression')), 'features', 'x0') == 'eligible'
    assert column_status(evaluate(data, AnalysisConfig(method='wilcoxon')), 'features', 'x0') == 'eligible'
    assert column_status(evaluate(data, AnalysisConfig(method='normality')), 'features', 'x0') == 'unavailable'
    assert column_status(evaluate(data, AnalysisConfig(method='regression')), 'target', 'x0') == 'unavailable'
    # Underflowed standard deviation alone is not a constant-column proof.
    data['summary'][0].update(min=1e-300, max=2e-300, std=0, unique_finite=2)
    assert column_status(evaluate(data, AnalysisConfig(method='normality')), 'features', 'x0') == 'eligible'


def test_joint_method_requires_a_varying_predictor_distinct_from_target():
    data = profile(width=2)
    data['summary'][0].update(min=1, max=1, unique_finite=1)
    data['columns'][0]['unique'] = 1
    result = evaluate(data, AnalysisConfig(method='regression'))
    assert column_status(result, 'features', 'x0') == 'eligible'
    assert result['methods']['regression']['status'] == 'unavailable'
    assert result['methods']['correlation']['status'] == 'unavailable'
    assert result['methods']['wilcoxon']['status'] == 'eligible'
    assert result['methods']['gaussian_mixture']['status'] == 'eligible'
    data['summary'][1].update(min=2, max=2, unique_finite=1)
    data['columns'][1]['unique'] = 1
    result = evaluate(data)
    assert result['methods']['kmeans']['status'] == 'unavailable'
    assert result['methods']['hdbscan']['status'] == 'eligible'
    assert result['methods']['agglomerative_clustering']['status'] == 'eligible'


def test_approximate_categories_never_prove_a_group_or_class_unusable():
    data = profile()
    data['columns'][2].update(dtype='VARCHAR', numeric=False, unique=1, unique_approximate=True)
    result = evaluate(data, AnalysisConfig(method='ttest'))
    assert column_status(result, 'group', 'x2') == 'unknown'
    data['columns'][2]['unique_approximate'] = False
    assert column_status(evaluate(data, AnalysisConfig(method='ttest')), 'group', 'x2') == 'unavailable'


def test_native_numeric_categories_and_signed_zero_do_not_use_float_summary_cardinality():
    data = profile()
    data['columns'][1].update(dtype='BIGINT', unique=2)
    data['summary'][1].update(unique_finite=1, min=9007199254740992, max=9007199254740992)
    assert column_status(evaluate(data, AnalysisConfig(method='ttest')), 'group', 'x1') == 'eligible'
    data['columns'][1].update(dtype='DOUBLE', unique=1)
    data['summary'][1].update(min=0, max=0)
    assert column_status(evaluate(data, AnalysisConfig(method='logistic_classification')), 'target', 'x1') == 'unknown'


def test_unversioned_legacy_summary_cannot_disable_inputs():
    data = profile()
    data.pop('statistics_version')
    data['summary'][0].update(count=0, unique_finite=0, min=0, max=0)
    result = evaluate(data, AnalysisConfig(method='normality'))
    assert column_status(result, 'features', 'x0') == 'unknown'


def test_optional_optimization_relation_can_be_constant():
    data = profile()
    data['columns'][2].update(dtype='VARCHAR', numeric=False, unique=1)
    result = evaluate(data, AnalysisConfig(method='linear_programming'))
    assert column_status(result, 'group', 'x2') == 'eligible'


@pytest.mark.parametrize(('method', 'role'), [('kaplan_meier', 'event_column'), ('cox_ph', 'event_column'), ('association_rules', 'features'), ('fpgrowth', 'features'), ('eclat', 'features')])
def test_binary_roles_reject_only_proven_absence_of_usable_indicators(method, role):
    data = profile()
    for summary in data['summary']:
        summary['non_binary'] = summary['count']
    result = evaluate(data, AnalysisConfig(method=method))
    assert column_status(result, role, 'x0') == 'unavailable'
    assert result['roles'][role]['x0']['reasons'] == ['Requires 0/1 indicators']
    assert result['methods'][method]['status'] == 'unavailable'
    data['summary'][0]['non_binary'] = 1
    assert column_status(evaluate(data, AnalysisConfig(method=method)), role, 'x0') != 'unavailable'
    data['summary'][0].pop('non_binary')
    assert column_status(evaluate(data, AnalysisConfig(method=method)), role, 'x0') == 'unknown'
    data['summary'][0].update(non_binary=0, min=0, max=0, unique_finite=1)
    data['columns'][0]['unique'] = 1
    # Event count and outcome inference are cohort checks; all-zero indicators
    # must not be rejected as an invalid 0/1 domain.
    assert column_status(evaluate(data, AnalysisConfig(method=method)), role, 'x0') == 'eligible'


def test_distinct_role_assignment_not_current_selection_controls_method_gate():
    data = profile(width=1)
    assert evaluate(data)['methods']['regression']['status'] == 'unavailable'
    data = profile(width=2)
    result = evaluate(data, AnalysisConfig(method='regression', features=['x0'], target='x0'))
    assert result['methods']['regression']['status'] == 'eligible'
    assert column_status(result, 'target', 'x0') == 'eligible'
    assert result['config_issues']


def test_primary_order_is_typed_but_legacy_categorical_targets_accept_dates():
    data = profile()
    data['columns'][1].update(dtype='TIMESTAMP', numeric=False)
    data['columns'][2].update(dtype='VARCHAR', numeric=False)
    result = evaluate(data, AnalysisConfig(method='ruptures'))
    assert column_status(result, 'order_column', 'x1') == 'eligible'
    assert column_status(result, 'order_column', 'x2') == 'unavailable'
    legacy = evaluate(data, AnalysisConfig(method='logistic_classification'))
    additional = evaluate(data, AnalysisConfig(method='decision_tree_classification'))
    assert column_status(legacy, 'target', 'x1') == 'eligible'
    assert column_status(additional, 'target', 'x1') == 'unavailable'


@pytest.mark.parametrize('method', ['cusum', 'pettitt', 'autoregression', 'arima'])
def test_single_measurement_time_models_explain_constant_feature_before_run(method):
    data = profile()
    data['columns'][0]['unique'] = 1
    data['summary'][0].update(min=1, max=1, unique_finite=1)
    result = evaluate(data, AnalysisConfig(method=method))
    assert column_status(result, 'features', 'x0') == 'unavailable'
    assert column_status(evaluate(data, AnalysisConfig(method='seasonal_decompose')), 'features', 'x0') == 'eligible'


def test_secondary_order_keys_allow_text_and_check_counts_and_overlap():
    data = profile()
    data['columns'][2].update(dtype='VARCHAR', numeric=False)
    config = AnalysisConfig(method='ruptures', features=['x0'], order_columns=['x1', 'x2'])
    result = evaluate(data, config)
    assert column_status(result, 'order_column', 'x2') == 'unavailable'
    assert column_status(result, 'order_columns', 'x2') == 'eligible'
    assert result['config_issues'] == []
    data['columns'][2]['missing'] = 99
    assert column_status(evaluate(data, config), 'order_columns', 'x2') == 'unavailable'
    assert evaluate(data, config)['config_issues']
    config.order_columns = ['x1', 'x0']
    assert evaluate(data, config)['config_issues']


def test_evaluator_does_not_mutate_persisted_profile():
    data = profile()
    original = deepcopy(data)
    evaluate(data, AnalysisConfig(method='normality'))
    assert data == original


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    return storage.save('measurements', pd.DataFrame({'x': range(30), 'y': range(30, 60)}))['id']


def forbid_data_work(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail('Availability must never read source rows or construct missing statistics')
    for module, name in [(storage, 'get'), (execution, 'profile'), (engine, 'session'), (statistics, 'ensure')]:
        monkeypatch.setattr(module, name, fail)


def test_endpoint_uses_one_persisted_profile_without_get_ensure_or_scan(dataset, monkeypatch):
    from app.main import app
    forbid_data_work(monkeypatch)
    with TestClient(app) as client:
        response = client.post(f'/api/datasets/{dataset}/analysis/availability', json={'config': {'method': 'regression', 'features': ['x'], 'target': 'y'}})
    assert response.status_code == 200, response.text
    assert response.json()['methods']['regression']['status'] == 'eligible'
    assert response.json()['config_issues'] == []


def test_legacy_absent_profile_remains_unknown_and_is_not_written(dataset, monkeypatch):
    with storage.connect() as conn:
        conn.execute('UPDATE datasets SET profile_json=NULL WHERE id=?', (dataset,))
    forbid_data_work(monkeypatch)
    result = availability(dataset)
    assert result['metadata_status'] == 'unknown'
    assert result['methods']['normality']['status'] == 'unknown'
    with storage.connect() as conn:
        assert conn.execute('SELECT profile_json FROM datasets WHERE id=?', (dataset,)).fetchone()[0] is None
