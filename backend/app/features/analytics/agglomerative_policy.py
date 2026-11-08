"""Pure settings and quadratic resource policy for bounded hierarchical clustering."""
import math
import numbers
from fastapi import HTTPException
MAX_ROWS=2000
MAX_FEATURES=20
WORK_UNITS_LIMIT=100000000
DISTANCE_MEMORY_LIMIT=64*1024*1024


def options(request):
    h=request.hyperparameters
    return {'n_clusters':h.agglomerative_clusters,'linkage':h.agglomerative_linkage,
            'metric':h.agglomerative_metric,'compute_full_tree':True,'compute_distances':True}


def budget(request,features=None):
    dimensions=max(1,len(request.features if features is None else features))
    cap=min(MAX_ROWS,math.isqrt(WORK_UNITS_LIMIT//dimensions))
    while cap>0 and 16*cap*cap+8*cap*dimensions>DISTANCE_MEMORY_LIMIT:cap-=1
    return {'row_budget':cap,'max_fit_rows':MAX_ROWS,'max_features':MAX_FEATURES,'features':dimensions,
            'work_units_limit':WORK_UNITS_LIMIT,'estimated_work_units':cap*cap*dimensions,
            'distance_memory_limit_bytes':DISTANCE_MEMORY_LIMIT,
            'estimated_distance_memory_bytes':16*cap*cap+8*cap*dimensions,
            'policy':'N²D work proxy and conservative 16N²+8ND byte distance/cohort storage proxy; these are bounds on selected fitting inputs, not wall-time or RSS guarantees.'}


def validate(request,features):
    if request.execution_mode not in {'auto','exact','sample'}:
        raise HTTPException(422,'Agglomerative clustering supports auto, exact or uniform complete-row sample execution.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Agglomerative clustering does not support model storage, scenarios or parameter search.')
    if not 1<=len(features)<=MAX_FEATURES:
        raise HTTPException(422,'Agglomerative clustering requires 1–20 numeric features.')
    h=request.hyperparameters
    if isinstance(h.agglomerative_clusters,bool) or not isinstance(h.agglomerative_clusters,numbers.Integral) or not 1<=h.agglomerative_clusters<=20:
        raise HTTPException(422,'Agglomerative cluster count must be 1–20.')
    if h.agglomerative_linkage not in {'ward','complete','average','single'} or h.agglomerative_metric not in {'euclidean','manhattan','cosine'}:
        raise HTTPException(422,'Choose a supported agglomerative linkage and distance metric.')
    if h.agglomerative_linkage=='ward' and h.agglomerative_metric!='euclidean':
        raise HTTPException(422,'Ward linkage requires Euclidean distance; choose Euclidean or another linkage.')
