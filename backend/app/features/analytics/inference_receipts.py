"""Bounded aggregate Fisher evidence safe for assistant and shared views."""
from copy import deepcopy


FISHER_FIELDS = frozenset({
    'test', 'confidence_level', 'p_value', 'p_status', 'conditional_odds_ratio',
    'odds_ratio_status', 'ci_lower', 'ci_lower_status', 'ci_upper', 'ci_upper_status',
    'effect_status', 'odds_direction', 'support_width', 'conditional_support_limit',
    'worker_timeout_seconds', 'sampled', 'confidence_interval_method',
    'population_rows', 'eligible_rows', 'selected_rows', 'excluded_invalid_rows',
    'unselected_eligible_rows',
})


def public_fisher_receipt(value):
    if not isinstance(value, dict):
        return None
    result = {key: deepcopy(item) for key, item in value.items()
              if key in FISHER_FIELDS and (item is None or isinstance(item, (str, int, float, bool)))}
    for key in ('row_levels', 'column_levels'):
        if isinstance(value.get(key), list):
            result[key] = [{name: deepcopy(level[name]) for name in ('label', 'type', 'value')
                            if name in level and isinstance(level[name], (str, int, float, bool))}
                           for level in value[key][:2] if isinstance(level, dict)]
    return result
