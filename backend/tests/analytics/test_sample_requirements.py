"""Safe metadata-only method gates must not turn lower bounds into adequacy claims."""
import json
from pathlib import Path

import pytest

from app.features.analytics.methodology import ADDITIONAL_METHODS, CATEGORIES
from app.features.analytics.sample_requirements import (
    LEGACY_CHANGES, LEGACY_CLASSIFIERS, LEGACY_MINING, LEGACY_REGRESSIONS,
    complete_row_minimum, sample_requirements,
    minimum_source_rows,
)


def test_all_methods_have_generated_required_lower_bounds():
    requirements = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)
    registered = {method for category in CATEGORIES for method in category['methods']}
    assert set(requirements) == registered
    for entry in requirements.values():
        assert isinstance(entry['minimum_rows'], int) and entry['minimum_rows'] >= 0
        assert entry['unit'] == 'dataset_rows'
        assert entry['scope'] == 'necessary_lower_bound'
        assert entry['reason']
    root = Path(__file__).resolve().parents[3]
    generated = json.loads((root / 'frontend/src/features/analytics/analysisCatalog.generated.json').read_text())
    assert generated['sample_requirements'] == requirements


@pytest.mark.parametrize(('method', 'minimum'), [
    ('descriptive', 0), ('ecdf', 1), ('qq', 1), ('mcnemar', 1),
    ('chi_square', 2), ('fisher_exact', 2), ('onesample_t', 2), ('paired_t', 2),
    ('welch_anova', 2), ('bootstrap_mean_ci', 2), ('normality', 3), ('wilcoxon', 3),
    ('ttest', 4), ('anova', 4), ('mannwhitney', 4), ('kruskal', 10), ('levene', 6),
    ('ks_2samp', 2), ('hdbscan', 2), ('agglomerative_clustering', 2), ('gaussian_mixture', 2),
    ('seasonal_decompose', 4), ('ruptures', 4), ('autoregression', 40),
    ('regression', 5), ('regression_compare', 12), ('ridge', 20),
    ('dagostino_normality', 8), ('bayesian_mean', 2), ('linear_programming', 1),
])
def test_boundaries_cover_grouped_paired_specialized_and_adjustable_methods(method, minimum):
    requirement = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)[method]
    assert requirement['minimum_rows'] == minimum


def test_welch_summary_path_is_not_blocked_by_inference_only_requirements():
    entry = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)['welch_anova']
    assert entry['minimum_rows'] == 2
    assert entry['minimum_groups'] == 2
    assert entry['inference_min_per_group'] == 2
    assert entry['preserves_unavailable_inference']
    assert 'min_per_group' not in entry


def test_minimum_hdbscan_size_can_be_selected_below_adjustable_defaults():
    import pandas as pd
    from fastapi import HTTPException
    from app.analysis import AnalysisConfig
    from app.features.analytics.density_hierarchy import validate_cohort
    request = AnalysisConfig(method='hdbscan', features=['x'],
                             hyperparameters={'hdbscan_min_cluster_size': 2, 'hdbscan_min_samples': 2})
    values = pd.DataFrame({'x': [0., 1.]})
    assert validate_cohort(values, request, ['x']).summary['eligible_rows'] == 2
    with pytest.raises(HTTPException):
        validate_cohort(values.iloc[:1], request, ['x'])


def test_welch_real_summary_retains_one_measurement_per_group():
    import pandas as pd
    from app.analysis import AnalysisConfig
    from app.features.analytics.welch_anova import run_frame
    result = run_frame(pd.DataFrame({'x': [1., 3.], 'group': ['a', 'b']}),
                       AnalysisConfig(method='welch_anova', features=['x'], group='group'))
    assert result['used_rows'] == 2
    assert result['welch_test']['test_status'] != 'computed'


def test_additional_contracts_are_reused_and_forecasts_reserve_the_smallest_holdout():
    requirements = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)
    for method, spec in ADDITIONAL_METHODS.items():
        entry = requirements[method]
        if spec['family'] != 'forecast':
            assert entry['minimum_rows'] == spec['minimum_rows']
            continue
        fraction = spec['controls']['holdout_fraction']['minimum']
        assert entry['minimum_holdout_fraction'] == fraction
        assert int(entry['minimum_rows'] * (1 - fraction)) >= spec['minimum_rows']
        assert int((entry['minimum_rows'] - 1) * (1 - fraction)) < spec['minimum_rows']
        assert entry['minimum_rows'] == 45


def test_shared_generic_minimum_keeps_existing_preflight_semantics():
    from app.advanced_analysis import REGRESSIONS, CHANGES
    from app.features.analytics.preflight import CLASSIFIERS, MINING
    assert LEGACY_REGRESSIONS == REGRESSIONS
    assert LEGACY_CHANGES == CHANGES
    assert LEGACY_CLASSIFIERS == CLASSIFIERS
    assert LEGACY_MINING == MINING
    assert complete_row_minimum('regression', 10) == 12
    assert complete_row_minimum('hotelling', 10) == 11
    assert complete_row_minimum('regression_compare', 10) == 14
    assert complete_row_minimum('gaussian_mixture', 2, mixture_components=7) == 7
    assert complete_row_minimum('paired_t', 2) == 2
    assert complete_row_minimum('wilcoxon', 2) == 3
    # Group count constraints are separate from this generic finite-cohort check.
    assert complete_row_minimum('ttest', 1) == 3


def test_catalog_construction_does_not_read_data_and_returns_independent_objects(monkeypatch):
    from app import engine, storage

    def forbidden(*args, **kwargs):
        pytest.fail('Method lower bounds must not query data or compute statistics.')

    monkeypatch.setattr(engine, 'session', forbidden)
    monkeypatch.setattr(storage, 'metadata_profile', forbidden)
    first = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)
    first['normality']['minimum_rows'] = 100
    first['hdbscan']['dynamic_notes'].clear()
    second = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)
    assert second['normality']['minimum_rows'] == 3
    assert second['hdbscan']['dynamic_notes']


@pytest.mark.parametrize(('method', 'minimum'), [
    ('ttest', 4), ('anova', 4), ('mannwhitney', 4), ('kruskal', 10),
    ('levene', 6), ('ks_2samp', 2), ('autoregression', 40), ('wilcoxon', 3),
])
def test_recommendation_never_selects_below_executable_cohort_floor(method, minimum, monkeypatch):
    from app import engine
    from app.analysis import AnalysisConfig
    from app.features.analytics.feature_candidates import rank

    def forbidden(*args, **kwargs):
        pytest.fail('Shared recommendation floors must not scan source data.')

    monkeypatch.setattr(engine, 'session', forbidden)
    names = ['short', 'enough', 'paired']
    columns = [{'name': name, 'dtype': 'DOUBLE', 'numeric': True, 'missing': 0, 'unique': 100}
               for name in names]
    stats = {name: {'count': minimum if name != 'short' else minimum - 1,
                    'joint_count': minimum if name != 'short' else minimum - 1,
                    'unique_count': minimum, 'std': 1., 'min': 0., 'max': 2.}
             for name in names}
    result = rank(columns, stats, 100, AnalysisConfig(method=method))
    candidates = {item['column']: item for item in result['candidates']}
    assert minimum_source_rows(method) == result['minimum_valid_rows'] == minimum
    assert not candidates['short']['eligible']
    assert 'insufficient_valid_values' in candidates['short']['reasons']
    assert candidates['enough']['eligible']
    assert 'short' not in result['selected']


def test_welch_keeps_stronger_recommendation_heuristic_without_disabling_summaries():
    from app.analysis import AnalysisConfig
    from app.features.analytics.feature_candidates import rank
    columns = [{'name': 'empty', 'dtype': 'DOUBLE', 'numeric': True, 'missing': 10, 'unique': 0}]
    stats = {'empty': {'count': 0, 'joint_count': 0, 'unique_count': 0, 'min': None, 'max': None}}
    result = rank(columns, stats, 10, AnalysisConfig(method='welch_anova'))
    assert result['minimum_valid_rows'] == 2
    assert not result['selected']
    assert sample_requirements(CATEGORIES, ADDITIONAL_METHODS)['welch_anova']['preserves_unavailable_inference']
