"""Bounded nearest-center inference for represented finite Float64 coordinates."""
from collections import OrderedDict
from decimal import Decimal,localcontext
import numpy as np

WORKSPACE_BYTES=8*1024*1024
CACHE_ROWS=2048


def assign(values,centers):
    """Keep ordinary NumPy distances; exact relative scores resolve risky rows.

    Removing the common x² term changes no argmin. Decimal4096 retains the full
    finite-Float64 product exponent range and cancellation across ≤30 features.
    The roundoff margin triggers verification, never an approximate tie choice.
    Input/model batches are owned by callers; this helper's distance workspace
    and duplicate-row cache are independently bounded.
    """
    x=np.asarray(values,dtype=float);c=np.asarray(centers,dtype=float)
    if (x.ndim!=2 or c.ndim!=2 or not 1<=c.shape[0]<=12 or not 1<=c.shape[1]<=30
        or x.shape[1]!=c.shape[1] or not np.isfinite(x).all() or not np.isfinite(c).all()):
        raise ValueError('Nearest-center coordinates must be finite matching matrices with 1–30 features and 1–12 centers.')
    result=np.empty(len(x),dtype=np.intp)
    if not len(x):return result
    if len(c)==1:return np.zeros(len(x),dtype=np.intp)
    width=x.shape[1];chunk=max(1,WORKSPACE_BYTES//(16*len(c)*width))
    cache=OrderedDict();relative=None
    def exact(row):
        nonlocal relative
        with localcontext() as precision:
            precision.prec=4096
            if relative is None:
                decimal=[[Decimal.from_float(float(value)) for value in center] for center in c]
                active=[i for i in range(width) if any(center[i]!=decimal[0][i] for center in decimal[1:])]
                differences=[[center[i]-decimal[0][i] for i in active] for center in decimal]
                constants=[sum((center[i]*center[i]-decimal[0][i]*decimal[0][i] for i in active),Decimal(0)) for center in decimal]
                relative=active,differences,constants
            active,differences,constants=relative
            key=tuple(float(row[i]) for i in active)
            if key in cache:
                cache.move_to_end(key);return cache[key]
            point=[Decimal.from_float(value) for value in key]
            scores=[constant-2*sum((value*delta for value,delta in zip(point,difference)),Decimal(0)) for constant,difference in zip(constants,differences)]
            label=min(range(len(scores)),key=scores.__getitem__)  # first exact tie
            cache[key]=label
            if len(cache)>CACHE_ROWS:cache.popitem(last=False)
            return label
    for start in range(0,len(x),chunk):
        block=x[start:start+chunk]
        with np.errstate(over='ignore',under='ignore',invalid='ignore'):
            difference=block[:,None,:]-c[None,:,:]
            squared=difference*difference
            distance=np.sum(squared,axis=2)
            risky=(~np.isfinite(distance)).any(axis=1)|((difference!=0)&(squared<np.finfo(float).tiny)).any(axis=(1,2))
            nearest=np.partition(distance,1,axis=1)[:,:2]
            # Conservative arithmetic uncertainty bound. Verification uses exact
            # scores, with no epsilon used to merge genuinely distinct centers.
            margin=8*(width+2)*np.finfo(float).eps*np.max(nearest,axis=1)
            risky|=(nearest[:,1]-nearest[:,0])<=margin
        labels=np.argmin(distance,axis=1)
        del difference,squared
        for index in np.flatnonzero(risky):labels[index]=exact(block[index])
        result[start:start+len(block)]=labels
    return result
