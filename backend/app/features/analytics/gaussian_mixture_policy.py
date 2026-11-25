"""Pure settings validation and structural fitting budget; never imports sklearn."""
from fastapi import HTTPException

WORK_UNITS_LIMIT=100_000_000
MAX_ROWS=10_000
MAX_FEATURES=10


def options(request):
    h=request.hyperparameters
    return {'n_components':h.mixture_components,'covariance_type':h.covariance_type,
            'reg_covar':h.reg_covar,'n_init':h.gmm_n_init,'max_iter':h.max_iter,
            'tol':h.mixture_tol,'init_params':h.mixture_init,'random_state':h.seed}


def budget(request,features=None):
    d=max(1,len(request.features if features is None else features))
    params=options(request)
    dimension_cost=d*d if params['covariance_type'] in {'full','tied'} else d
    per_row=params['n_components']*dimension_cost*params['n_init']*params['max_iter']
    return {'row_budget':min(MAX_ROWS,WORK_UNITS_LIMIT//max(1,per_row)),
            'row_limit':MAX_ROWS,'feature_count':d,'components':params['n_components'],
            'covariance_type':params['covariance_type'],'dimension_cost':dimension_cost,
            'n_init':params['n_init'],'max_iter':params['max_iter'],
            'work_units_limit':WORK_UNITS_LIMIT,'work_per_row':per_row,
            'cost_formula':'rows * components * dimension_cost * n_init * max_iter',
            'budget_meaning':'Structural work proxy, not a wall-time SLA'}


def validate(request,features):
    if request.execution_mode not in {'auto','exact','sample'}:
        raise HTTPException(422,'Gaussian mixture supports auto, exact or uniform complete-row sample execution.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Gaussian mixture does not support model storage, scenarios or parameter search.')
    if not 1<=len(features)<=MAX_FEATURES:
        raise HTTPException(422,'Gaussian mixture requires 1–10 numeric features.')
    details=budget(request,features)
    if details['row_budget']<max(2,request.hyperparameters.mixture_components):
        raise HTTPException(422,'These Gaussian mixture settings leave too few fitting rows; reduce components, features, starts or iterations.')
    return details
