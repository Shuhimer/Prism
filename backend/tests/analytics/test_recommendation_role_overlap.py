"""Regression coverage for role columns that also occur in stale feature lists."""
import pytest

from app.analysis import AnalysisConfig
from app.features.analytics.additional.catalog import FORECASTS, GROUPED, TARGETED
from app.features.analytics.feature_candidates import rank, required_roles


@pytest.mark.parametrize('method', sorted(TARGETED))
def test_additional_target_role_survives_feature_overlap(method):
    request = AnalysisConfig(method=method, features=['target'], target='target')

    assert 'target' in required_roles(request)


@pytest.mark.parametrize('method', sorted(GROUPED))
def test_additional_group_role_survives_feature_overlap(method):
    request = AnalysisConfig(method=method, features=['group'], target='target', group='group')

    assert 'group' in required_roles(request)


@pytest.mark.parametrize('method', sorted(FORECASTS))
def test_additional_order_role_survives_feature_overlap(method):
    request = AnalysisConfig(method=method, features=['order'], order_column='order')

    assert 'order' in required_roles(request)


@pytest.mark.parametrize(
    ('method', 'features', 'target', 'group', 'order', 'role'),
    [
        ('gam', ['x', 'y'], 'y', '', '', 'y'),
        ('decision_tree_classification', ['x', 'class_code'], 'class_code', '', '', 'class_code'),
        ('mixed_effects', ['x', 'group'], 'y', 'group', '', 'group'),
        ('bartlett', ['measurement', 'group'], '', 'group', '', 'group'),
        ('arima', ['measurement', 'order'], '', '', 'order', 'order'),
        ('regression', ['x', 'y'], 'y', '', '', 'y'),
    ],
)
def test_rank_excludes_overlapping_role_from_recommendations(method, features, target, group, order, role):
    request = AnalysisConfig(
        method=method,
        features=features,
        target=target,
        group=group,
        order_column=order,
    )
    columns = [
        {'name': name, 'dtype': 'DOUBLE', 'numeric': True, 'unique': 100, 'missing': 0}
        for name in {'x', 'y', 'class_code', 'group', 'measurement', 'order'}
    ]
    metric = {
        'count': 100,
        'joint_count': 100,
        'unique_count': 100,
        'std': 29.0,
        'min': 0.0,
        'max': 99.0,
        'mean': 49.5,
        'non_binary': 100,
    }

    result = rank(columns, {column['name']: metric for column in columns}, 100, request)
    candidate = next(item for item in result['candidates'] if item['column'] == role)

    assert not candidate['eligible']
    assert 'role_column' in candidate['reasons']
    assert role not in result['selected']
