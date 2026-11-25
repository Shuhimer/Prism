"""Compact selection contracts derived from shared method policies and roles."""
from ...analysis import AnalysisConfig
from .feature_candidates import required_roles
from .feature_policy import feature_policy
from .preflight import GROUPED, CLASSIFIERS
from .additional.catalog import GROUPED as ADDITIONAL_GROUPED, CLASSIFIERS as ADDITIONAL_CLASSIFIERS


def selection_contract(method):
    policy = feature_policy(method)
    request = AnalysisConfig(method=method, target='target',
                             group='group' if method in GROUPED | ADDITIONAL_GROUPED else '',
                             order_column='order_column', event_column='event_column')
    roles = list(dict.fromkeys(required_roles(request)))
    categorical = method in CLASSIFIERS | ADDITIONAL_CLASSIFIERS
    role_types = {
        'target': 'scalar categorical class' if categorical else 'non-negative integer event counts under equal exposure' if method == 'poisson_regression' else 'numeric duration' if method in {'kaplan_meier', 'cox_ph'} else 'numeric outcome or constraint RHS',
        'group': 'scalar categorical group distinct from measurements and target',
        'order_column': 'numeric or typed date/time order; Prophet requires typed date/time',
        'event_column': 'binary numeric event indicator (0 censored, 1 event)',
    }
    mode = policy['mode']
    dtype = 'any' if mode == 'descriptive' else 'none' if mode == 'survival' else 'scalar categorical' if mode in {'categorical_single', 'categorical_pair', 'binary_paired'} else 'numeric'
    features = {**policy, 'dtype': dtype, 'selection_modes': ['explicit']}
    if method in {'descriptive', 'mutual_information'}:
        features['selection_modes'].append('all_columns')
    if method == 'mutual_information':
        features['all_columns'] = 'Screen every numeric predictor except the specified outcome. Omit predictor names in this mode.'
        features['explicit'] = 'Screen the supplied numeric predictors. Preserve the user’s selected subset and choose predictor_scope:selected.'
    return {'features': features, 'required_roles': roles,
            'role_types': {name: role_types[name] for name in roles},
            'selection': 'Discover metadata across the full schema. Choose outcome/group/order from the user objective, not spread ranking. Preserve any feature subset specified by the user. Recommend features after assigning roles, and validate the chosen features with the execution filters. Ask only if a semantic decision remains ambiguous.'}
