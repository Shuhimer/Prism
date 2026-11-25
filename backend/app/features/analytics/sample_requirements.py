"""Conservative sample lower bounds from the service's execution contracts.

Dataset row counts can prove a method impossible, but can never prove that its
selected complete cohort, study design or settings are valid. No data is read.
The legacy numeric preflight shares ``complete_row_minimum`` with this catalog.
"""
from functools import lru_cache


LEGACY_REGRESSIONS = frozenset({'ridge', 'lasso', 'elasticnet', 'huber', 'quantile_regression',
    'random_forest_regression', 'gradient_boosting_regression', 'svr', 'pls_regression'})
LEGACY_CLASSIFIERS = frozenset({'logistic_classification', 'random_forest_classification', 'gradient_boosting_classification'})
LEGACY_MINING = frozenset({'kmeans', 'pca', 'dbscan', 'isolation_forest', 'lof'})
LEGACY_CHANGES = frozenset({'cusum', 'pettitt'})

BASE_REASON = 'This is an implementation lower bound, not a guarantee of adequate power or valid assumptions. Missing values and settings can require more rows.'
GROUP_REASON = 'Each required group needs enough valid measurements. Group sizes are checked after selecting the grouping and measurement columns.'
PAIRED_REASON = 'Rows must contain complete matched observations. Equal column counts do not establish matching.'
CATEGORY_REASON = 'The required category levels must remain in complete observations; total rows alone cannot establish a valid category table.'
WELCH_REASON = 'Group summaries remain available when Welch inference cannot be computed; inspect the reported group eligibility.'
SERIES_REASON = 'Time models need a chronological training window and separate holdout rows. Ordering, gaps and selected settings are checked later.'


def complete_row_minimum(method, feature_count, *, mixture_components=1):
    """Existing generic preflight minimum, before group/setting-specific checks."""
    if method in LEGACY_CLASSIFIERS:
        return 30
    if method == 'friedman' or method in LEGACY_CHANGES:
        return 10
    if method in LEGACY_REGRESSIONS:
        return 20
    if method == 'regression_compare':
        return max(12, feature_count + 4)
    if method in LEGACY_MINING | {'regression', 'cox_ph', 'kaplan_meier'}:
        return max(5, feature_count + 2)
    if method == 'hotelling':
        return feature_count + 1
    if method in {'onesample_t', 'paired_t', 'ks_2samp', 'vif'}:
        return 2
    if method == 'gaussian_mixture':
        return max(2, mixture_components)
    if method in {'descriptive', 'association_rules'}:
        return 1
    return 3


def sample_requirements(categories, additional):
    """All registered methods, using lowest permitted settings rather than defaults.

    Additional estimators already declare their hard cohort floor in catalog.json.
    The few aggregate/ordered handlers bypass generic numeric preflight; their
    structural bounds below preserve available summary/degenerate-result paths.
    """
    methods = [method for category in categories for method in category['methods']]
    result = {}
    for method in methods:
        spec = additional.get(method)
        minimum = int(spec['minimum_rows']) if spec else complete_row_minimum(method, 2 if method in {'hotelling', 'correlation', 'association_rules'} else 3 if method == 'friedman' else 1)
        entry = {'minimum_rows': minimum, 'unit': 'dataset_rows', 'reason': BASE_REASON,
                 'scope': 'necessary_lower_bound', 'dynamic_notes': []}
        if spec:
            family = spec['family']
            if family == 'forecast':
                training = minimum
                fraction = spec['controls']['holdout_fraction']['minimum']
                while int(minimum * (1 - fraction)) < training:
                    minimum += 1
                entry.update(minimum_rows=minimum, minimum_training_rows=training,
                             minimum_holdout_fraction=fraction, reason=SERIES_REASON)
            if family == 'classification':
                entry.update(minimum_groups=2, min_per_group=4, reason=GROUP_REASON)
            elif family == 'mixed':
                entry.update(minimum_groups=3, min_per_group=3, reason=GROUP_REASON)
            elif method == 'bartlett':
                entry.update(minimum_groups=2, min_per_group=2, reason=GROUP_REASON)
        if method in LEGACY_CLASSIFIERS:
            entry.update(minimum_groups=2, min_per_group=4, reason=GROUP_REASON)
        group_floor = {'ttest': 2, 'anova': 2, 'mannwhitney': 2, 'kruskal': 5, 'levene': 3, 'ks_2samp': 1}.get(method)
        if group_floor is not None:
            entry.update(minimum_rows=max(minimum, 2 * group_floor), minimum_groups=2,
                         min_per_group=group_floor, reason=GROUP_REASON)
        if method in {'paired_t', 'wilcoxon', 'friedman', 'kendall'}:
            entry['reason'] = PAIRED_REASON
        # Specialized handlers: preserve summaries even when inference is absent.
        overrides = {'descriptive': 0, 'ecdf': 1, 'qq': 1, 'bootstrap_mean_ci': 2,
                     'binomial_test': 1, 'sign_test': 1, 'chi_square_gof': 1,
                     'hdbscan': 2, 'agglomerative_clustering': 2, 'chi_square': 2,
                     'fisher_exact': 2, 'mcnemar': 1, 'welch_anova': 2,
                     'seasonal_decompose': 4, 'autoregression': 40, 'ruptures': 4}
        if method in overrides:
            entry['minimum_rows'] = overrides[method]
        if method in {'chi_square', 'fisher_exact', 'mcnemar', 'binomial_test', 'chi_square_gof'}:
            entry['reason'] = CATEGORY_REASON
        if method == 'vif':
            entry['dynamic_notes'].append('At least two common finite observations are required. Linear dependence and constant predictors are reported for each column.')
        if method == 'sign_test':
            entry['dynamic_notes'].append('At least one non-tied finite observation is required; ties to the specified null median are excluded from inference.')
        if method == 'welch_anova':
            entry.update(reason=WELCH_REASON, minimum_groups=2, inference_min_per_group=2,
                         preserves_unavailable_inference=True)
        if method == 'descriptive':
            entry['preserves_unavailable_inference'] = True
        if method in LEGACY_REGRESSIONS | LEGACY_CLASSIFIERS | LEGACY_MINING | {'regression', 'regression_compare', 'hotelling', 'cox_ph'}:
            entry['dynamic_notes'].append('Selected feature count, rank, class balance and evaluation settings can increase the required cohort.')
        if method in {'hdbscan', 'agglomerative_clustering', 'gaussian_mixture'}:
            entry['dynamic_notes'].append('Cluster/component settings can increase the required cohort; the method is not blocked solely by its adjustable defaults.')
        if method in {'seasonal_decompose', 'autoregression', 'ruptures'}:
            entry['dynamic_notes'].append('The selected period, lag count or segment settings can require a longer complete chronological window.')
        if spec and spec['family'] in {'clustering', 'embedding', 'anomaly', 'feature_selection', 'regression'}:
            entry['dynamic_notes'].append('Model parameters and the selected complete cohort are checked before execution.')
        result[method] = entry
    return result


@lru_cache(maxsize=1)
def _registered_requirements():
    # Load after module initialization: feature recommendation and catalog
    # generation both import these contracts, so avoid an eager import cycle.
    from .methodology import CATEGORIES, ADDITIONAL_METHODS
    return sample_requirements(CATEGORIES, ADDITIONAL_METHODS)


def minimum_source_rows(method):
    """Shared immutable scalar bound for recommendation, independent of defaults."""
    return _registered_requirements()[method]['minimum_rows']
