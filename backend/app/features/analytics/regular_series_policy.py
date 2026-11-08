"""Request policy for one-measurement ordered decomposition; no fitting."""
from fastapi import HTTPException
from .regular_series import settings,MAX_ROWS

def options(request):
    h=request.hyperparameters
    return {'scope':{'exact':'full'}.get(request.execution_mode,request.execution_mode),
            'window_rows':h.series_window_rows,'max_rows':MAX_ROWS,
            'grid':h.series_grid,'time_zone':h.series_time_zone}

def validate_settings(request,features=None):
    if request.execution_mode not in {'auto','exact','latest'}:
        raise HTTPException(422,'Seasonal decomposition supports auto, exact or latest contiguous windows, not random samples.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Seasonal decomposition does not support model storage, scenarios or parameter search.')
    if request.order_columns:
        raise HTTPException(422,'Seasonal decomposition uses the single order_column field; multiple order_columns are unsupported.')
    if request.group or request.target:
        raise HTTPException(422,'Seasonal decomposition uses one measurement and one order column, without group or target.')
    if features is not None and (len(features)!=1 or not request.order_column or request.order_column in features):
        raise HTTPException(422,'Seasonal decomposition requires one numeric feature and a different order column.')
    settings(**options(request))
