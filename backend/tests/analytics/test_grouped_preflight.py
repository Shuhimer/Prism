import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app import sql_analysis, storage
from app.analysis import AnalysisConfig
from app.features.analytics.availability import OVERLAP, evaluate
from app.features.analytics.feature_candidates import recommend
from app.features.analytics.preflight import check


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')


@pytest.mark.parametrize('method', ['ttest', 'mannwhitney'])
@pytest.mark.parametrize('mode', ['auto', 'exact'])
def test_full_group_universe_includes_groups_without_finite_measurements(method, mode):
    dataset = storage.save('missing group measurements', pd.DataFrame({
        'label': ['a'] * 4 + ['b'] * 4 + ['c'] * 4,
        'measurement': [*range(8), *([np.nan] * 4)],
    }))['id']
    request = AnalysisConfig(method=method, features=['measurement'], group='label', execution_mode=mode)
    preflight = check(dataset, request)
    assert not preflight['valid']
    assert any('exactly two groups' in reason and 'contains 3' in reason for reason in preflight['errors'])
    with pytest.raises(HTTPException):
        sql_analysis.run(dataset, request)


@pytest.mark.parametrize('method', ['anova', 'ttest', 'levene'])
def test_zero_within_group_variance_respects_the_executable_result_contract(method):
    dataset = storage.save('constant within groups', pd.DataFrame({
        'label': ['a'] * 4 + ['b'] * 4,
        'measurement': [1] * 4 + [2] * 4,
    }))['id']
    request = AnalysisConfig(method=method, features=['measurement'], group='label')
    preflight = check(dataset, request)
    if method == 'levene':
        assert not preflight['valid']
        assert any('variation within at least one group' in error for error in preflight['errors'])
        with pytest.raises(HTTPException):
            sql_analysis.run(dataset, request)
    else:
        assert preflight['valid'] and not preflight['errors']
        assert any('test statistic and p-value will be unavailable' in warning for warning in preflight['warnings'])
        result = sql_analysis.run(dataset, request)
        receipt = result['anova_test'] if method == 'anova' else result['mean_inference']
        assert receipt['p_value'] is None
        assert receipt['test_status'].startswith('unavailable')


def test_grouped_recommendation_checks_measurements_after_group_assignment():
    dataset = storage.save('unequal coverage', pd.DataFrame({
        'label': ['a'] * 8 + ['b'] * 8,
        'usable': range(16),
        'one_group_only': [*range(8), *([np.nan] * 8)],
    }))['id']
    request = AnalysisConfig(method='ttest', group='label')
    result = recommend(dataset, request)
    assert result['selected'] == ['usable']
    assert result['group_screening']['checked_columns'] == 2
    excluded = next(item for item in result['candidates'] if item['column'] == 'one_group_only')
    assert not excluded['eligible']
    assert 'group_cohort_unavailable' in excluded['reasons']
    assert 'The smallest group has 0.' in excluded['group_issues'][0]
    assert check(dataset, request.model_copy(update={'features': result['selected']}))['valid']


def test_grouped_recommendation_checks_lower_ranked_batches():
    partial = [*range(40), *([np.nan] * 40)]
    frame = pd.DataFrame({f'decoy_{index}': partial for index in range(50)})
    frame['usable'] = [*range(10), *([np.nan] * 30), *range(10), *([np.nan] * 30)]
    frame['label'] = ['a'] * 40 + ['b'] * 40
    dataset = storage.save('wide grouped inputs', frame)['id']
    request = AnalysisConfig(method='ttest', group='label')

    result = recommend(dataset, request)
    assert result['group_screening']['checked_columns'] == 51
    assert result['selected'] == ['usable']
    assert check(dataset, request.model_copy(update={'features': result['selected']}))['valid']


def test_bartlett_group_ignores_inactive_target_from_previous_method():
    dataset = storage.save('grouped analysis', pd.DataFrame({
        'label': ['a'] * 12 + ['b'] * 12,
        'measurement': range(24),
    }))['id']
    request = AnalysisConfig(method='bartlett', features=['measurement'], group='label', target='label')
    assert check(dataset, request)['valid']
    assert sql_analysis.run(dataset, request)['method'] == 'bartlett'


def test_role_overlap_blocks_metadata_and_recommendation_for_optional_group():
    dataset = storage.save('optimization inputs', pd.DataFrame({'x': range(30), 'rhs': range(30)}))
    request = AnalysisConfig(method='linear_programming', features=['x'], target='rhs', group='rhs', objective={'x': 1})
    assert OVERLAP in evaluate(dataset, request)['config_issues']
    result = recommend(dataset['id'], request)
    assert result['selected'] == []
    assert f'group: {OVERLAP}' in result['warnings']


def test_vif_preflight_warns_when_rows_do_not_outnumber_varying_predictors():
    dataset = storage.save('saturated candidate design', pd.DataFrame({'a': [1, 2], 'b': [3, 4], 'constant': [1, 1]}))['id']
    request = AnalysisConfig(method='vif', features=['a', 'b'])
    checked = check(dataset, request)
    assert checked['valid'] and checked['valid_rows'] == 2
    assert any('can force linear dependence' in warning for warning in checked['warnings'])
    with_constant = check(dataset, request.model_copy(update={'features': ['a', 'constant']}))
    assert with_constant['valid']
    assert not any('can force linear dependence' in warning for warning in with_constant['warnings'])

    recommended = recommend(dataset, request)
    assert recommended['minimum_valid_rows'] == 2
    assert set(recommended['selected']) == {'a', 'b', 'constant'}


@pytest.mark.parametrize('method', ['normality', 'dagostino_normality'])
def test_independent_preflight_reports_failed_columns_at_applicable_severity(method):
    dataset = storage.save('independent measurements', pd.DataFrame({
        'good': range(36), 'constant': [1] * 36, 'empty': [float('nan')] * 36,
    }))['id']
    request = AnalysisConfig(method=method, features=['good', 'constant'])
    partial = check(dataset, request)
    assert partial['valid'] and not partial['errors']
    assert any(warning.startswith('constant:') for warning in partial['warnings'])
    unavailable = check(dataset, request.model_copy(update={'features': ['constant', 'empty']}))
    assert not unavailable['valid'] and not unavailable['warnings']
    assert len(unavailable['errors']) == 2
