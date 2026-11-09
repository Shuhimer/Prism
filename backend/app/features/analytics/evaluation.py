"""Shared validation assumptions and factual evaluation receipts.

Declaring independence is not a statistical verification. Legacy callers may
leave it unknown, but their results must retain that uncertainty.
"""
from fastapi import HTTPException

RANDOM_SPLIT_METHODS = frozenset({
    'regression', 'regression_compare', 'ridge', 'lasso', 'elasticnet', 'huber',
    'quantile_regression', 'random_forest_regression', 'gradient_boosting_regression',
    'svr', 'pls_regression', 'logistic_classification', 'random_forest_classification',
    'gradient_boosting_classification',
})
from .additional.catalog import SUPERVISED
RANDOM_SPLIT_METHODS=RANDOM_SPLIT_METHODS | SUPERVISED
UNKNOWN_WARNING = ('Observation independence is unspecified. Random holdout metrics have '
                   'unverified assumptions; time-dependent or repeated-group observations '
                   'need a suitable split before these metrics are used for decisions.')


def validation_policy(request):
    errors, warnings = [], []
    if request.method in RANDOM_SPLIT_METHODS:
        if request.observation_unit in {'time', 'grouped'}:
            errors.append('Random holdout is not supported for time-dependent or grouped observations. '
                          'Use a suitable chronological/group split workflow; do not relabel dependent observations as independent.')
        elif request.observation_unit == 'unknown':
            warnings.append(UNKNOWN_WARNING)
        if request.method == 'regression_compare' and request.observation_unit != 'independent':
            errors.append('Regression comparison requires declared independent observations.')
    return {'errors': errors, 'warnings': warnings}


def enforce(request):
    policy = validation_policy(request)
    if policy['errors']:
        raise HTTPException(422, '; '.join(policy['errors']))
    return policy


def record(result, request, *, kind, split, train_rows, test_rows, seed=None,
           requested_test_fraction=None, **details):
    from uuid import uuid4
    evaluation_id=result.get('evaluation',{}).get('evaluation_id') or uuid4().hex
    result['evaluation'] = {
        'evaluation_id':evaluation_id,
        **result.get('evaluation', {}), 'schema_version': 2,
        'evaluation_kind': kind, 'split': split,
        'observation_unit': request.observation_unit,
        'assumption_status': ('unverified_assumptions' if request.observation_unit == 'unknown'
                              else 'declared_independent') if request.method in RANDOM_SPLIT_METHODS
                              else 'method_specific',
        'train_rows': int(train_rows), 'test_rows': int(test_rows), 'seed': seed,
        'requested_test_fraction': requested_test_fraction,
        'actual_test_fraction': (test_rows / (train_rows + test_rows)
                                 if kind == 'holdout' and train_rows + test_rows else None),
        **details,
    }
    return result


def annotate(result, request):
    for warning in validation_policy(request)['warnings']:
        if warning not in result['notes']:
            result['notes'].append(warning)
    return result


def public_evaluation(evidence):
    """Only display evidence may cross a dashboard share boundary, never row IDs."""
    if not isinstance(evidence, dict):
        return None
    fields = {'evaluation_id','schema_version', 'evaluation_kind', 'assumption_status', 'observation_unit',
              'split', 'train_rows', 'test_rows', 'seed', 'requested_test_fraction',
              'actual_test_fraction'}
    return {key: value for key, value in evidence.items()
            if key in fields and (value is None or type(value) in (str, int, float))}
