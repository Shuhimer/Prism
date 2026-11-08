"""Pure IID mean-bootstrap options and request-local family resource policy."""
from contextlib import contextmanager
from contextvars import ContextVar
import math
import numbers
import numpy as np
from fastapi import HTTPException

MAX_ROWS=10000
MAX_FEATURES=30
WORK_UNITS_LIMIT=100000000
BLOCK_MEMORY_LIMIT=16*1024*1024
_family_count=ContextVar('bootstrap_requested_family_count',default=1)


@contextmanager
def family_scope(count):
    token=_family_count.set(max(_family_count.get(),int(count),1))
    try:yield
    finally:_family_count.reset(token)


def options(request):
    h=request.hyperparameters
    return {'resamples':h.bootstrap_resamples,'method':h.bootstrap_method,
            'confidence_level':request.confidence_level,'seed':h.seed}


def budget(request,features=None):
    names=getattr(request,'features',[]) if features is None else features
    family=max(_family_count.get(),len(set(names)),1)
    resamples=int(request.hyperparameters.bootstrap_resamples)
    rows=min(MAX_ROWS,WORK_UNITS_LIMIT//max(1,resamples*family))
    block=min(256,max(1,BLOCK_MEMORY_LIMIT//max(1,16*rows)))
    return {'row_budget':rows,'max_fit_rows':MAX_ROWS,'family_size':family,'resamples':resamples,
            'work_units_limit':WORK_UNITS_LIMIT,'estimated_family_work_units':rows*resamples*family,
            'block_memory_limit_bytes':BLOCK_MEMORY_LIMIT,'draw_block_rows':block,
            'estimated_block_bytes':16*rows*block,'replicate_bank_bytes':np.dtype(np.longdouble).itemsize*resamples,'row_workspace_bytes':16*rows,
            'cohort_seed':42,'policy':f'Joint B×N×requested-family budget; 16×N×block bytes for int64 indices plus indexed Float64 values, with a separate B×{np.dtype(np.longdouble).itemsize} byte native-longdouble mean bank and 16×N row reduction workspace. Not an RSS or wall-time guarantee.'}


def validate(request,features):
    if request.execution_mode not in {'auto','exact','sample'}:
        raise HTTPException(422,'Bootstrap mean intervals support auto, exact or uniform complete-row sample execution.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Bootstrap mean intervals do not support model storage, scenarios or parameter search.')
    if getattr(request,'observation_unit','unknown') in {'time','grouped'}:
        raise HTTPException(422,'Ordinary row bootstrap requires independent observations; declared time/grouped designs need a design-specific resampling method.')
    if not 1<=len(features)<=MAX_FEATURES:
        raise HTTPException(422,'Select 1–30 numeric measurements; each mean interval uses its own finite observations.')
    h=request.hyperparameters
    if isinstance(h.bootstrap_resamples,bool) or not isinstance(h.bootstrap_resamples,numbers.Integral) or not 199<=h.bootstrap_resamples<=100000:
        raise HTTPException(422,'Bootstrap resamples must be an integer from 199 to 100000.')
    if h.bootstrap_method not in {'percentile','basic'}:
        raise HTTPException(422,'Choose the percentile or basic bootstrap interval method; BCa is unsupported.')
    if not math.isfinite(request.confidence_level) or not .5<=request.confidence_level<=.999:
        raise HTTPException(422,'Bootstrap confidence level must be finite and between .5 and .999.')
