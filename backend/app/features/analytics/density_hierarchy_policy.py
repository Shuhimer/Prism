"""Pure bounded standardized-Euclidean HDBSCAN settings, not legacy DBSCAN."""
import math
import numbers
from fastapi import HTTPException
MAX_ROWS=2000
MAX_FEATURES=20
WORK_UNITS_LIMIT=100000000
DISTANCE_MEMORY_LIMIT=64*1024*1024


def effective_min_samples(request):
    h=request.hyperparameters
    return h.hdbscan_min_samples or h.hdbscan_min_cluster_size


def options(request):
    h=request.hyperparameters
    return {'min_cluster_size':h.hdbscan_min_cluster_size,'min_samples':effective_min_samples(request),
            'cluster_selection_method':h.hdbscan_selection_method,'allow_single_cluster':h.hdbscan_allow_single_cluster,
            'cluster_selection_epsilon':h.hdbscan_selection_epsilon,'metric':'euclidean','algorithm':'brute','n_jobs':1,'copy':True}


def budget(request,features=None):
    dimensions=max(1,len(getattr(request,'features',[]) if features is None else features))
    cap=min(MAX_ROWS,math.isqrt(WORK_UNITS_LIMIT//dimensions))
    while cap>0 and 16*cap*cap+8*cap*dimensions>DISTANCE_MEMORY_LIMIT:cap-=1
    return {'row_budget':cap,'max_fit_rows':MAX_ROWS,'max_features':MAX_FEATURES,'features':dimensions,
            'work_units_limit':WORK_UNITS_LIMIT,'estimated_work_units':cap*cap*dimensions,
            'distance_memory_limit_bytes':DISTANCE_MEMORY_LIMIT,'estimated_distance_memory_bytes':16*cap*cap+8*cap*dimensions,
            'policy':'Conservative selected-cohort N²D work and 16N²+8ND distance/input storage proxies; not process RSS or wall-time guarantees.'}


def validate(request,features):
    if request.execution_mode not in {'auto','exact','sample'}:
        raise HTTPException(422,'HDBSCAN supports auto, exact or uniform complete-row sample execution.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'HDBSCAN does not support model storage, scenarios or parameter search.')
    if not 1<=len(features)<=MAX_FEATURES:raise HTTPException(422,'HDBSCAN requires 1–20 numeric features.')
    h=request.hyperparameters
    for value,low,label in [(h.hdbscan_min_cluster_size,2,'minimum cluster size'),(h.hdbscan_min_samples,0,'minimum samples')]:
        if isinstance(value,bool) or not isinstance(value,numbers.Integral) or not low<=value<=MAX_ROWS:
            raise HTTPException(422,f'HDBSCAN {label} must be an integer from {low} to {MAX_ROWS}.')
    if h.hdbscan_selection_method not in {'eom','leaf'}:raise HTTPException(422,'Choose eom or leaf HDBSCAN cluster selection.')
    if not math.isfinite(h.hdbscan_selection_epsilon) or not 0<=h.hdbscan_selection_epsilon<=10:
        raise HTTPException(422,'HDBSCAN selection epsilon must be finite from 0 to 10 standardized-distance units.')
    if h.hdbscan_selection_method=='leaf' and h.hdbscan_selection_epsilon>0:
        raise HTTPException(422,'This installed sklearn HDBSCAN runtime does not support leaf selection with positive selection epsilon. Keep epsilon at 0 for leaf, or choose eom for a positive standardized-distance epsilon.')
