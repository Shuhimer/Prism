"""Fixed biased Yule–Walker/Durbin PACF of an already regular finite cohort."""
import math
import numbers
import numpy as np
from fastapi import HTTPException
from scipy.fft import rfft,irfft,next_fast_len
from scipy.stats import norm


def evaluate(values,max_lag=40,reference_level=.95):
    x=np.asarray(values,dtype=np.float64)
    if x.ndim!=1 or not 3<=len(x)<=100000 or not np.isfinite(x).all():
        raise HTTPException(422,'PACF requires 3–100000 finite regular ordered observations; no rows are dropped.')
    if isinstance(max_lag,bool) or not isinstance(max_lag,numbers.Integral) or not 1<=max_lag<=1000:
        raise HTTPException(422,'PACF maximum lag must be an integer from 1 to 1000.')
    if not math.isfinite(reference_level) or not .5<=reference_level<=.999:
        raise HTTPException(422,'PACF reference level must be finite between .5 and .999.')
    n=len(x);limit=min(int(max_lag),n-2)
    band=float(norm.ppf((1+reference_level)/2)/math.sqrt(n))
    result={'status':'computed','n':n,'requested_lags':int(max_lag),'effective_lags':limit,
        'estimator':'biased_yule_walker_durbin_levinson','covariance_normalization':'common N denominator; zero-padded linear FFT',
        'reference_band':{'lower':-band,'upper':band,'level':reference_level,'kind':'pointwise_white_noise_reference',
        'qualification':'Approximate individual-lag white-noise reference; not a simultaneous or general PACF confidence interval, independence proof or automatic order-selection rule.'}}
    with np.errstate(over='ignore',invalid='ignore'):z=x-x[0]
    if not np.isfinite(z).all():z=x/np.max(np.abs(x))
    scale=float(np.max(np.abs(z)))
    if scale==0:
        result.update(status='unavailable_constant',data=[{'lag':k,'value':None,'status':'unavailable_constant'} for k in range(limit+1)],innovation_variance=None)
        return result
    z=z/scale;z=z-z.mean()
    spectrum=rfft(z,n=next_fast_len(2*n-1))
    covariance=irfft(spectrum*np.conj(spectrum),n=next_fast_len(2*n-1))[:limit+1]/n
    if not np.isfinite(covariance).all() or covariance[0]<=0:
        result.update(status='unavailable_numerical',data=[{'lag':k,'value':None,'status':'unavailable_numerical'} for k in range(limit+1)],innovation_variance=None)
        return result
    rho=covariance/covariance[0];rho[0]=1.
    data=[{'lag':0,'value':1.,'status':'reference_identity'}]
    previous=np.empty(0);variance=1.
    for k in range(1,limit+1):
        if variance<=128*np.finfo(float).eps:
            break
        coefficient=float((rho[k]-np.dot(previous,rho[k-1:0:-1]))/variance)
        if not math.isfinite(coefficient) or abs(coefficient)>1:
            break
        updated=np.r_[previous-coefficient*previous[::-1],coefficient]
        next_variance=variance*(1-coefficient*coefficient)
        if not math.isfinite(next_variance) or next_variance<0:break
        data.append({'lag':k,'value':coefficient,'status':'finite'})
        previous=updated;variance=next_variance
    if len(data)<limit+1:
        result['status']='partial_unavailable'
        data.extend({'lag':k,'value':None,'status':'unavailable_ill_conditioned'} for k in range(len(data),limit+1))
    result.update(data=data,innovation_variance=float(variance),numeric_policy='Finite Float64 anchor differences before scaling; normalized biased covariance; no clipping, ridge or pseudoinverse')
    return result
