"""Discoverable input contracts for optional views of existing analysis IDs."""


def extend(result):
    roles = result['input_roles']
    for method in ['logistic_classification', 'random_forest_classification', 'gradient_boosting_classification']:
        roles[method]['positive_class'] = {
            'parameter': 'classification_positive_class', 'default': None,
            'choices': 'Actual preflight class_levels labels under the same normalization used for fitting.',
            'binary_only': True,
            'meaning': 'Probability/diagnostic reporting orientation only; unchanged fit, split, confusion order and decision threshold.',
            'legacy': 'Null retains the recorded second fitted class. Missing old probability evidence is not refitted.',
        }
    roles['welch_anova']['contrast_family'] = {
        'parameter': 'welch_contrasts', 'choices': ['none', 'all_pairs'], 'default': 'none',
        'family': 'All requested features times all typed source-group pairs, including unavailable comparisons.',
        'maximum_comparisons': 5700, 'direction': 'Canonical first group minus second group.',
        'adjustment': 'One Holm family after all requested features; separate from omnibus-feature Holm.',
        'intervals': 'Requested confidence_level pointwise t intervals, not simultaneous or Games–Howell.',
        'omnibus_gate': False,
        'agent_detail': 'get_analysis_result contrast_offset and contrast_limit paginate approved rows with exact omissions.',
    }
    for method in ['ecdf', 'qq']:
        roles[method] = {
            'features': {'kind': 'independent_numeric', 'minimum': 1, 'maximum': 30},
            'minimum_finite_rows_per_feature': 1, 'constant_or_singleton': 'Valid descriptive distribution; no normality conclusion.',
            'execution_modes': ['auto', 'exact', 'sample'],
            'scope': 'Full filtered-source counts/ranks before bounded display, or an explicitly requested bounded uniform sample.',
            'receipt': 'distribution_diagnostic', 'source_selection': False,
        }
    for method in ['kmeans', 'pca', 'dbscan', 'isolation_forest', 'lof']:
        roles[method] = {
            **roles.get(method, {}), 'features': {'kind': 'numeric_joint', 'minimum': 1, 'maximum': 30},
            'projection': 'A single coordinate uses a display-only zero strip, never a second model input.',
            **({'components': 'hyperparameters.pca_components: 1–min(10, selected feature count).'} if method == 'pca' else {}),
        }
    roles['kaplan_meier'] = {
        **roles.get('kaplan_meier', {}), 'required_roles': ['target', 'event_column'],
        'features': {'kind': 'none', 'minimum': 0, 'maximum': 0},
        'artifact': 'Same-cohort right-continuous survival steps, time-zero baseline, aggregate risk/event/censor evidence.',
        'uncertainty': 'Greenwood standard error is not a confidence band; no independent-censoring proof or PH test.',
    }
    return result
