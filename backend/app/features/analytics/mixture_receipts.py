"""Explicit bounded component aggregates, excluding observation allocations."""
import math


SCALARS = frozenset({'covariance_type', 'components', 'converged', 'n_iter', 'lower_bound',
                     'aic', 'bic', 'log_likelihood', 'likelihood_space', 'fitted_rows',
                     'displayed_rows', 'parameter_count', 'means_status', 'covariance_status',
                     'plot_coordinate_space', 'raw_mean_precision_limited_count'})
BUDGET_FIELDS = frozenset({'row_budget', 'row_limit', 'feature_count', 'components',
                           'covariance_type', 'dimension_cost', 'n_init', 'max_iter',
                           'work_units_limit', 'work_per_row', 'cost_formula', 'budget_meaning'})


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def numeric(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def vector(value, limit):
    return [numeric(item) for item in value[:limit]] if isinstance(value, list) else []


def status_vector(value, limit):
    return [item if isinstance(item, str) and item in {'finite', 'overflow', 'underflow', 'unavailable_precision'} else None
            for item in value[:limit]] if isinstance(value, list) else []


def authorized_mixture_receipt(value):
    if not isinstance(value, dict):
        return None
    result = {key: item for key, item in value.items() if key in SCALARS and scalar(item)}
    for key in ('features', 'projection_features'):
        if isinstance(value.get(key), list):
            result[key] = [name for name in value[key][:10] if isinstance(name, str)]
    if isinstance(value.get('weights'), list):
        result['weights'] = vector(value['weights'], 8)
    if value.get('means_original') is None:
        result['means_original'] = None
    elif isinstance(value.get('means_original'), list):
        result['means_original'] = [vector(row, 10) for row in value['means_original'][:8]]
    if isinstance(value.get('means_status'), list):
        result['means_status'] = [status_vector(row, 10) for row in value['means_status'][:8]]
    if value.get('covariances_original') is None:
        result['covariances_original'] = None
    elif isinstance(value.get('covariances_original'), list):
        result['covariances_original'] = [[vector(row, 10) for row in matrix[:10]]
                                          for matrix in value['covariances_original'][:8] if isinstance(matrix, list)]
    if isinstance(value.get('covariance_status'), list):
        result['covariance_status'] = [[status_vector(row, 10) for row in matrix[:10]]
                                        for matrix in value['covariance_status'][:8] if isinstance(matrix, list)]
    scaler = value.get('scaler')
    if isinstance(scaler, dict):
        result['scaler'] = {key: None if scaler[key] is None else vector(scaler[key], 10)
                            for key in ('center', 'scale') if key in scaler}
        for key in ('center_status', 'scale_status'):
            if isinstance(scaler.get(key), list):
                result['scaler'][key] = status_vector(scaler[key], 10)
        if isinstance(scaler.get('method'), str):
            result['scaler']['method'] = scaler['method']
        if isinstance(scaler.get('constant_features'), list):
            result['scaler']['constant_features'] = [name for name in scaler['constant_features'][:10] if isinstance(name, str)]
    membership = value.get('membership_summary')
    if isinstance(membership, dict):
        result['membership_summary'] = {key: numeric(item) for key, item in membership.items()
                                        if key in {'mean_max_responsibility', 'mean_entropy', 'min_entropy', 'max_entropy'}}
    budget = value.get('resource_budget')
    if isinstance(budget, dict):
        result['resource_budget'] = {key: item for key, item in budget.items() if key in BUDGET_FIELDS and scalar(item)}
    params = value.get('applied_parameters')
    if isinstance(params, dict):
        result['applied_parameters'] = {key: item for key, item in params.items()
                                        if key in {'n_components', 'covariance_type', 'reg_covar', 'n_init',
                                                   'max_iter', 'tol', 'random_state', 'init_params'} and scalar(item)}
    return result


def _range_warning(value):
    return any(_range_warning(item) for item in value) if isinstance(value, list) else value in ('overflow', 'underflow')


def public_mixture_receipt(value, *, projection_features=None, selection=None):
    """Diagnostics for the shared artifact, never a portable fitted mixture."""
    if not isinstance(value, dict):
        return None
    fields = {'covariance_type', 'components', 'converged', 'n_iter', 'likelihood_space',
              'fitted_rows', 'displayed_rows', 'plot_coordinate_space', 'raw_mean_precision_limited_count'}
    result = {key: item for key, item in value.items() if key in fields and scalar(item)}
    features = value.get('features') if isinstance(value.get('features'), list) else []
    result['feature_count'] = len(features)
    rendered = [name for name in (projection_features or [])[:2] if isinstance(name, str) and name in features]
    result['projection_features'] = rendered
    scaler = value.get('scaler') if isinstance(value.get('scaler'), dict) else {}
    constants = scaler.get('constant_features') if isinstance(scaler.get('constant_features'), list) else []
    result['constant_features'] = [name for name in rendered if name in constants]
    result['constant_feature_count'] = len(constants)
    result['original_unit_range_warning'] = any(_range_warning(item) for item in (
        value.get('means_status'), value.get('covariance_status'), scaler.get('center_status'), scaler.get('scale_status')))
    if isinstance(scaler.get('method'), str):
        result['scaling_method'] = scaler['method']
    budget = value.get('resource_budget')
    if isinstance(budget, dict):
        result['resource_budget'] = {key: item for key, item in budget.items() if key in BUDGET_FIELDS and scalar(item)}
    if isinstance(selection, dict):
        for key in ('population_rows', 'eligible_rows', 'selected_rows', 'excluded_invalid_rows', 'unselected_eligible_rows'):
            item = selection.get(key)
            if type(item) is int and item >= 0:
                result[key] = item
    return result
