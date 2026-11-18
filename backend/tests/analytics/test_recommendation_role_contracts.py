"""Metadata-proven role failures cannot yield executable feature suggestions."""
from copy import deepcopy

import pytest

from app.analysis import AnalysisConfig
from app.features.analytics.availability import _rules, evaluate, VARIATION
from app.features.analytics.feature_candidates import rank
from app.features.datasets.statistics import candidate_stats


def profile():
    names = ['x', 'constant', 'target', 'group', 'order_column', 'event_column']
    return {'rows': 100, 'statistics_version': 1,
            'columns': [{'name': name, 'dtype': 'DOUBLE', 'numeric': True,
                         'missing': 0, 'unique': 1 if name == 'constant' else 2,
                         'unique_approximate': False} for name in names],
            'summary': [{'column': name, 'count': 100, 'min': 0,
                         'max': 0 if name == 'constant' else 1,
                         'unique_finite': 1 if name == 'constant' else 2,
                         'unique_approximate': False, 'std': .5,
                         'mean': .5, 'non_binary': 0} for name in names]}


@pytest.mark.parametrize('method', sorted(_rules()))
def test_every_method_recommendation_obeys_known_required_role_failures(method):
    contract, _ = _rules()[method]
    for role in contract['required_roles']:
        data = profile()
        # No complete cohort can exceed this required role's marginal count.
        for item in data['summary']:
            if item['column'] == role:
                item['count'] = 0
        config = AnalysisConfig(method=method, target='target', group='group',
                                order_column='order_column', event_column='event_column')
        before = deepcopy(data), config.model_dump()
        available = evaluate(data, config)
        assert available['roles'][role][role]['status'] == 'unavailable'
        result = rank(data['columns'], candidate_stats(data), data['rows'], config)
        assert result['selected'] == []
        assert any(role + ':' in warning for warning in result['warnings'])
        assert (data, config.model_dump()) == before


@pytest.mark.parametrize('method', sorted(_rules()))
def test_every_method_screens_empty_and_wrong_type_measurements(method):
    data = profile()
    data['columns'].append({'name': 'text', 'dtype': 'VARCHAR', 'numeric': False,
                            'missing': 0, 'unique': 2, 'unique_approximate': False})
    data['summary'][0]['count'] = 0
    config = AnalysisConfig(method=method, target='target', group='group',
                            order_column='order_column', event_column='event_column')
    result = evaluate(data, config)
    contract, _ = _rules()[method]
    if contract['features']['minimum'] == 0:
        assert 'features' not in result['roles']
        return
    features = result['roles']['features']
    if method not in {'descriptive', 'welch_anova'}:
        assert features['x']['status'] == 'unavailable'
    if contract['features']['dtype'] == 'numeric':
        assert features['text']['status'] == 'unavailable'
        recommendation = rank(data['columns'], candidate_stats(data), 100, config)
        text = next(item for item in recommendation['candidates'] if item['column'] == 'text')
        assert not text['eligible'] and 'numeric_required' in text['reasons']


@pytest.mark.parametrize('method', ['regression', 'ridge', 'gam', 'mutual_information', 'mixed_effects'])
def test_constant_numeric_target_blocks_recommendation(method):
    data = profile()
    config = AnalysisConfig(method=method, target='constant', group='group')
    result = rank(data['columns'], candidate_stats(data), data['rows'], config)
    assert result['selected'] == []
    assert any('target:' in warning and 'distinct' in warning for warning in result['warnings'])


@pytest.mark.parametrize(('method', 'role', 'dtype'), [
    ('regression', 'target', 'VARCHAR'),
    ('decision_tree_classification', 'target', 'TIMESTAMP'),
    ('bartlett', 'group', 'TIMESTAMP'),
    ('prophet', 'order_column', 'DOUBLE'),
    ('cox_ph', 'event_column', 'VARCHAR'),
])
def test_wrong_required_role_type_blocks_recommendation(method, role, dtype):
    data = profile()
    for column in data['columns']:
        if column['name'] == role:
            column.update(dtype=dtype, numeric=dtype == 'DOUBLE')
    config = AnalysisConfig(method=method, target='target', group='group',
                            order_column='order_column', event_column='event_column')
    result = rank(data['columns'], candidate_stats(data), data['rows'], config)
    assert result['selected'] == []
    assert any(role + ':' in warning for warning in result['warnings'])


@pytest.mark.parametrize('method', ['pca', 'regression', 'gam', 'correlation'])
def test_explicit_constant_joint_selection_cannot_borrow_dataset_variation(method):
    data = profile()
    config = AnalysisConfig(method=method, features=['constant'], target='target')
    assert VARIATION in evaluate(data, config)['config_issues']
    if method != 'correlation':
        mixed = config.model_copy(update={'features': ['constant', 'x']})
        assert VARIATION not in evaluate(data, mixed)['config_issues']
