"""Conservative, metadata-only input availability; never a substitute for preflight.

Marginal counts are upper bounds on complete observations. Approximate cardinality,
joint missingness, study design and adjustable settings cannot establish validity.
This module neither discovers data nor calculates statistics on demand.
"""
from functools import lru_cache
import math

from pydantic import BaseModel, ConfigDict

from ...analysis import AnalysisConfig
from ...engine import numeric, temporal
from .additional.catalog import METHODS, CLASSIFIERS as ADDITIONAL_CLASSIFIERS
from .agent_inputs import selection_contract
from .categorical import allowed_dtype
from .methodology import CATEGORIES, ADDITIONAL_METHODS
from .sample_requirements import LEGACY_CLASSIFIERS, LEGACY_MINING, LEGACY_REGRESSIONS, sample_requirements
from .recommendation_constraints import COUNT_TARGET, count_target_domain


class AvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    config: AnalysisConfig | None = None


NUMERIC = 'Requires a numeric column.'
CATEGORY = 'Requires a numeric or text category column.'
ORDER = 'Requires a numeric or date/time column.'
TEMPORAL = 'Requires a date/time column.'
ROWS = 'The dataset has fewer rows than this method requires.'
COUNT = 'Too few valid values for this input.'
VARIATION = 'This input requires at least two distinct valid values.'
LEVELS = 'Too few distinct categories for this input.'
CATEGORY_LIMIT = 'Too many distinct categories for this method.'
SIGN_REFERENCE = 'Requires at least one value different from the reference median.'
UNKNOWN = 'Stored statistics are incomplete; availability will be checked before execution.'
ASSIGNMENT = 'There are not enough compatible columns for distinct input roles.'
MISSING = 'Select an existing column for every required input.'
FEATURE_COUNT = 'The number of selected columns is outside this method\'s supported range.'
OVERLAP = 'Use different columns for different input roles.'
BINARY = 'Requires 0/1 indicators'
SCOPE = 'Availability uses stored column metadata only. Complete observations, filters, study design and model settings are checked before execution.'

# These methods require variation in each individual measured column. A constant
# predictor remains permitted in joint models that also contain a varying feature.
_VARYING_FEATURE = frozenset({'normality', 'dagostino_normality', 'anderson_normality',
    'distribution_fit', 'kendall', 'kruskal', 'mannwhitney', 'levene', 'bartlett'})
_CLASSIFIERS = LEGACY_CLASSIFIERS | ADDITIONAL_CLASSIFIERS
_VARYING_JOINT = LEGACY_REGRESSIONS | LEGACY_CLASSIFIERS | LEGACY_MINING | {
    'regression', 'regression_compare', 'hotelling', 'friedman', 'cox_ph',
    'cusum', 'pettitt', 'autoregression', 'ruptures'}


@lru_cache(maxsize=1)
def _rules():
    requirements = sample_requirements(CATEGORIES, ADDITIONAL_METHODS)
    return {method: (selection_contract(method), requirement)
            for method, requirement in requirements.items()}


def _status(state='eligible', *reasons, **details):
    return {'status': state, 'reasons': list(reasons), **details}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _count(value):
    return int(value) if _number(value) and value >= 0 and int(value) == value else None


def _unique(column, summary, is_numeric):
    source = summary if is_numeric else column
    key = 'unique_finite' if is_numeric else 'unique'
    if source.get('unique_approximate') is not False:
        return None
    return _count(source.get(key))


def _constant(column, summary, is_numeric):
    if is_numeric:
        low, high = summary.get('min'), summary.get('max')
        if _number(low) and _number(high):
            if low != high:
                return False
            native = _unique(column, summary, False)
            # Float64 summary coordinates may merge native decimal/integer
            # distinctions. Conflicting native evidence cannot prove constancy.
            if native is not None and native > 1:
                return None
            if native is None and not str(column.get('dtype', '')).upper().startswith(('FLOAT', 'DOUBLE', 'REAL')):
                return None
            return True
    distinct = _unique(column, summary, is_numeric)
    return distinct <= 1 if distinct is not None else None


def _column_status(method, role, column, summary, rows, contract, requirement, config=None):
    dtype = str(column.get('dtype', ''))
    if not dtype:
        return _status('unknown', UNKNOWN)
    is_numeric = numeric(dtype)
    feature_kind = contract['features']['dtype']
    category = role == 'group' or role == 'target' and method in _CLASSIFIERS or role == 'features' and feature_kind == 'scalar categorical'
    if role == 'features' and feature_kind == 'any':
        return _status()
    if role == 'order_columns':
        pass  # Secondary tie-break keys may be text; only valid counts apply.
    elif role == 'order_column':
        if method == 'prophet' and not temporal(dtype):
            return _status('unavailable', TEMPORAL)
        if not (is_numeric or temporal(dtype)):
            return _status('unavailable', ORDER)
    elif category:
        # Legacy categorical handlers accept native scalar keys more broadly than
        # the newer explicit category contracts (including date-like labels).
        constrained = role == 'features' or method in METHODS or method in {'welch_anova', 'ks_2samp'}
        if constrained and not allowed_dtype(dtype):
            return _status('unavailable', CATEGORY)
    elif not is_numeric:
        return _status('unavailable', NUMERIC)

    # Welch retains every group summary even if no measured value is usable.
    if method == 'welch_anova' and role == 'features':
        return _status()
    valid = _count(summary.get('count')) if is_numeric else None
    missing = _count(column.get('missing'))
    if not is_numeric and rows is not None and missing is not None and missing <= rows:
        valid = rows - missing
    minimum = requirement['minimum_rows']
    if valid is not None and valid < minimum:
        return _status('unavailable', COUNT, minimum_rows=minimum, valid_rows_upper_bound=valid)
    binary = role == 'event_column' or role == 'features' and (method == 'association_rules' or METHODS.get(method, {}).get('family') == 'association')
    non_binary = _count(summary.get('non_binary'))
    # Persisted non_binary counts finite values only. Equality proves that no
    # possible selected subset contains a usable binary value. Mixed/unknown
    # domains stay selectable for the actual selected-cohort validation.
    if binary and valid is not None and valid > 0 and non_binary == valid:
        return _status('unavailable', BINARY, valid_rows_upper_bound=0)

    # Category contracts preserve native labels; finite numeric summaries may
    # merge large integer labels on conversion to Float64. Legacy classifiers
    # additionally preserve the signs of floating zero as distinct labels.
    distinct = _unique(column, summary, False if category else is_numeric)
    if role == 'target' and method in LEGACY_CLASSIFIERS and dtype.upper().startswith(('FLOAT', 'DOUBLE', 'REAL')):
        distinct = None
    levels = requirement.get('minimum_groups', 2) if category and role != 'features' else 2 if method in {'chi_square', 'fisher_exact'} else 0
    if role == 'group' and METHODS.get(method, {}).get('family') == 'optimization':
        levels = 0
    if category and levels and distinct is not None and distinct < levels:
        return _status('unavailable', LEVELS)
    category_limit = {'binomial_test': 2, 'chi_square_gof': 20}.get(method) if role == 'features' else None
    if category_limit is not None and distinct is not None and distinct > category_limit:
        return _status('unavailable', CATEGORY_LIMIT, maximum_categories=category_limit)
    single_varying = contract['features']['maximum'] == 1 and (method in _VARYING_JOINT or METHODS.get(method, {}).get('family') == 'forecast')
    varying = role == 'features' and (method in _VARYING_FEATURE or single_varying)
    varying |= role == 'target' and method not in _CLASSIFIERS and method not in {'kaplan_meier', 'cox_ph', 'poisson_regression'} and METHODS.get(method, {}).get('family') != 'optimization'
    constant = _constant(column, summary, is_numeric)
    if varying and constant is True:
        return _status('unavailable', VARIATION)
    count_domain = count_target_domain(dtype, summary) if method == 'poisson_regression' and role == 'target' else None
    if count_domain == 'unavailable':
        return _status('unavailable', COUNT_TARGET)
    if method == 'sign_test' and role == 'features' and constant is True and config is not None:
        reference = getattr(config, 'null_median', 0)
        # Native decimals/large integers can lose distinctions or equality to
        # the configured reference in Float64 metadata. Defer those to preflight.
        exact_coordinate = dtype.upper().startswith(('FLOAT', 'DOUBLE', 'REAL'))
        exact_coordinate |= _number(summary.get('min')) and abs(summary['min']) < 2**53 and 'INT' in dtype.upper()
        if exact_coordinate and summary.get('min') == reference:
            return _status('unavailable', SIGN_REFERENCE)
    if valid is None or binary and non_binary is None or varying and constant is None or category and (levels or category_limit is not None) and distinct is None or count_domain == 'unknown':
        return _status('unknown', UNKNOWN)
    return _status(valid_rows_upper_bound=valid)


def _can_assign(slots, roles, *, allow_unknown):
    """Tiny bipartite matching: required feature slots plus distinct semantic roles."""
    assigned = {}
    candidates = {role: [name for name, item in entries.items()
                        if item['status'] == 'eligible' or allow_unknown and item['status'] == 'unknown']
                  for role, entries in roles.items()}

    def augment(slot, seen):
        for name in candidates[slots[slot]]:
            if name in seen:
                continue
            seen.add(name)
            if name not in assigned or augment(assigned[name], seen):
                assigned[name] = slot
                return True
        return False

    return all(augment(slot, set()) for slot in range(len(slots)))


def _varying_features(method):
    family = METHODS.get(method, {}).get('family')
    return 2 if method == 'correlation' else int(method in _VARYING_JOINT or family is not None and family not in {'optimization', 'independent', 'association'})


def _feasibility_inputs(method, contract, roles, columns, summaries):
    """Require varying predictors without banning a constant additional predictor."""
    minimum = contract['features']['minimum']
    varying = _varying_features(method)
    slots = ['features'] * max(0, minimum - varying) + contract['required_roles']
    if not varying:
        return slots, roles
    measured = {}
    for name, status in roles['features'].items():
        constant = _constant(columns[name], summaries.get(name, {}), True)
        measured[name] = status if status['status'] == 'unavailable' else _status('unavailable', VARIATION) if constant is True else _status('unknown', UNKNOWN) if constant is None else status
    return ['varying_features'] * varying + slots, {**roles, 'varying_features': measured}


def evaluate(profile, config=None):
    """All method gates plus only the selected method's column matrix (O(M*C))."""
    rows = _count(profile.get('rows'))
    columns = {item['name']: item for item in profile.get('columns', []) if isinstance(item, dict) and isinstance(item.get('name'), str)}
    # Unversioned legacy summaries do not promise whole-source finite counts.
    # Preserve their schema, but never use them as rejection evidence.
    trusted = profile.get('statistics_version') == 1
    evidence = columns if trusted else {name: {'name': name, 'dtype': item.get('dtype', '')} for name, item in columns.items()}
    summaries = {item['column']: item for item in profile.get('summary', []) if trusted and isinstance(item, dict) and isinstance(item.get('column'), str)}
    methods, selected_roles = {}, {}
    rules = _rules()
    for method, (contract, requirement) in rules.items():
        names = ['features', *contract['required_roles']]
        if contract['features']['minimum'] == 0:
            names.remove('features')
        if config is not None and config.method == method and METHODS.get(method, {}).get('family') == 'optimization':
            names.append('group')  # Optional constraint label; not a feasibility requirement.
        if config is not None and config.method == method and method in {'cusum', 'pettitt', 'autoregression', 'ruptures'}:
            names.append('order_columns')
        selected_config = config if config is not None and config.method == method else None
        roles = {role: {name: _column_status(method, role, column, summaries.get(name, {}), rows, contract, requirement, selected_config)
                        for name, column in evidence.items()} for role in names}
        if config is not None and config.method == method:
            selected_roles = roles
        minimum = requirement['minimum_rows']
        if rows is not None and rows < minimum:
            item = _status('unavailable', ROWS)
        elif not columns:
            item = _status('unknown', UNKNOWN)
        else:
            slots, feasibility = _feasibility_inputs(method, contract, roles, evidence, summaries)
            if not _can_assign(slots, feasibility, allow_unknown=True):
                item = _status('unavailable', ASSIGNMENT)
            elif rows is None or not _can_assign(slots, feasibility, allow_unknown=False):
                item = _status('unknown', UNKNOWN)
            else:
                item = _status()
        methods[method] = {**item, 'minimum_rows': minimum}

    issues = []
    if config is not None:
        contract, _ = rules[config.method]
        # Older Kaplan–Meier settings mirrored duration in the feature list.
        # Its executor reads only the two semantic roles.
        features = [] if config.method == 'kaplan_meier' else config.features
        policy = contract['features']
        all_predictors = config.method == 'mutual_information' and config.algorithm_parameters.get('predictor_scope') == 'all_numeric'
        if all_predictors and features or not all_predictors and (
                len(features) < policy['minimum'] or policy['maximum'] is not None and len(features) > policy['maximum']):
            issues.append(FEATURE_COUNT)
        chosen = list(features)
        for role in contract['required_roles']:
            value = config.order_keys[0] if role == 'order_column' and config.order_keys else getattr(config, role, '')
            chosen.append(value)
            entry = selected_roles.get(role, {}).get(value)
            if entry is None:
                issues.append(MISSING)
            elif entry['status'] == 'unavailable':
                issues.extend(entry['reasons'])
        if METHODS.get(config.method, {}).get('family') == 'optimization' and config.group:
            chosen.append(config.group)
            entry = selected_roles['group'].get(config.group)
            if entry is None:
                issues.append(MISSING)
            elif entry['status'] == 'unavailable':
                issues.extend(entry['reasons'])
        for name in features:
            entry = selected_roles.get('features', {}).get(name)
            if entry is None:
                issues.append(MISSING)
            elif entry['status'] == 'unavailable':
                issues.extend(entry['reasons'])
        # A constant extra predictor is valid, but a chosen model still needs
        # enough potentially varying directions. Dataset-wide feasibility may
        # have been established by columns outside this explicit selection.
        varying = _varying_features(config.method)
        possible = sum(_constant(evidence[name], summaries.get(name, {}), True) is not True
                       for name in set(features) if name in evidence)
        if varying and features and possible < varying:
            issues.append(VARIATION)
        if 'order_columns' in selected_roles:
            for name in config.order_keys[1:]:
                chosen.append(name)
                entry = selected_roles['order_columns'].get(name)
                if entry is None:
                    issues.append(MISSING)
                elif entry['status'] == 'unavailable':
                    issues.extend(entry['reasons'])
        if len(chosen) != len(set(chosen)):
            issues.append(OVERLAP)
    return {'dataset_id': profile.get('id'), 'version_id': profile.get('version_id', profile.get('id')),
            'metadata_status': 'available' if columns and profile.get('statistics_available', bool(profile.get('statistics_version'))) else 'unknown',
            'methods': methods, 'roles': selected_roles, 'config_issues': list(dict.fromkeys(issues)), 'scope_note': SCOPE}


def availability(identifier, config=None):
    from ..datasets.persisted_profile import read
    return evaluate(read(identifier), config)
