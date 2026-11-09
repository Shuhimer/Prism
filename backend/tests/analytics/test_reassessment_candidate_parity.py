"""Recommendations must agree with the descriptive distribution input contract."""
import pytest
from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import rank


@pytest.mark.parametrize('method', ['ecdf', 'qq'])
@pytest.mark.parametrize('n', [1, 3])
def test_constant_and_singleton_are_eligible_descriptive_candidates(method, n):
    columns = [{'name': 'constant', 'dtype': 'DOUBLE', 'numeric': True, 'unique': 1, 'missing': 0}]
    statistics = {'constant': {'count': n, 'joint_count': n, 'unique_count': 1, 'std': 0., 'min': 7., 'max': 7.}}
    result = rank(columns, statistics, n, AnalysisConfig(method=method, features=['constant']))
    candidate = result['candidates'][0]
    assert candidate['eligible']
    assert 'constant' in candidate['reasons']
    assert 'no_variation' not in candidate['reasons']
    assert result['selected'] == ['constant']


def test_shapiro_does_not_inherit_descriptive_eligibility():
    columns = [{'name': 'constant', 'dtype': 'DOUBLE', 'numeric': True, 'unique': 1, 'missing': 0}]
    result = rank(columns, {'constant': {'count': 1, 'unique_count': 1, 'min': 7., 'max': 7.}},
                  1, AnalysisConfig(method='normality', features=['constant']))
    assert not result['candidates'][0]['eligible']
    assert result['selected'] == []
