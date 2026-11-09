"""Pure stable mean-test effects and pointwise t intervals; no row selection."""
from decimal import Decimal,localcontext
import math
import numpy as np
from fastapi import HTTPException
from scipy import stats


def _decimal(value):
    return value if isinstance(value,Decimal) else Decimal.from_float(float(value))


def summarize(values):
    """Reference raw-observation moments; caller decides complete-case membership."""
    x=np.asarray(values,dtype=np.float64)
    if x.ndim!=1 or not np.isfinite(x).all() or len(x)<2:
        raise HTTPException(422,'Mean inference needs at least two finite observations in the declared cohort.')
    with localcontext() as context:
        context.prec=1100
        mean=sum((Decimal.from_float(float(v)) for v in x),Decimal(0))/len(x)
        variance=sum(((Decimal.from_float(float(v))-mean)**2 for v in x),Decimal(0))/(len(x)-1)
    return {'n':len(x),'mean':mean,'variance':variance}


def _summary(summary):
    n=int(summary['n']);mean=_decimal(summary['mean']);variance=_decimal(summary['variance'])
    if n<2 or not mean.is_finite() or not variance.is_finite() or variance<0:
        raise HTTPException(422,'Mean inference requires n≥2 and finite stable mean/nonnegative sample variance.')
    return n,mean,variance


def _put(receipt,name,value,status=None):
    if value is None:
        receipt.update({name:None,name+'_status':status or 'unavailable',name+'_text':None});return
    value=_decimal(value);number=float(value)
    state=status or ('overflow' if not math.isfinite(number) else 'underflow' if number==0 and value!=0 else 'finite')
    receipt.update({name:number if name=='p_value' or state not in {'overflow','underflow'} else None,name+'_status':state,name+'_text':str(value)})


def _evaluate(estimate,se,df,confidence_level,*,null_mean,estimand,direction,n_first,n_second=None):
    if not math.isfinite(confidence_level) or not .5<=confidence_level<=.999:
        raise HTTPException(422,'Confidence level must be finite between .5 and .999.')
    receipt={'test_status':'computed' if se>0 else 'unavailable_zero_variance','confidence_level':confidence_level,
        'coverage':'pointwise','estimand':estimand,'direction':direction,'n_first':n_first,'n_second':n_second,
        'null_mean':float(null_mean),'interval_status':'computed' if se>0 else 'degenerate_empirical',
        'assumptions':'Independent representative observations and normal/appropriate mean approximation; paired inference applies to matched within-row differences.'}
    for key,value in [('estimate',estimate),('standard_error',se),('df',df)]:_put(receipt,key,value)
    critical=Decimal.from_float(float(stats.t.ppf((1+confidence_level)/2,float(df))))
    margin=critical*se
    _put(receipt,'ci_lower',estimate-margin);_put(receipt,'ci_upper',estimate+margin)
    if se==0:
        _put(receipt,'statistic',None,'unavailable_zero_variance');_put(receipt,'p_value',None,'unavailable_zero_variance')
    else:
        statistic=(estimate-null_mean)/se
        p=float(2*stats.t.sf(abs(float(statistic)),float(df)))
        _put(receipt,'statistic',statistic);_put(receipt,'p_value',p,'underflow' if p==0 else 'finite')
    return receipt


def one_sample(summary,null_mean=0,confidence_level=.95,*,estimand='mean',direction=''):
    n,mean,variance=_summary(summary)
    reference=_decimal(null_mean)
    if not reference.is_finite():raise HTTPException(422,'Reference mean must be finite.')
    with localcontext() as context:
        context.prec=80
        return _evaluate(mean,(variance/n).sqrt(),Decimal(n-1),confidence_level,null_mean=reference,
            estimand=estimand,direction=direction,n_first=n)


def welch(first,second,confidence_level=.95,*,direction='first_minus_second'):
    n,a,va=_summary(first);m,b,vb=_summary(second)
    with localcontext() as context:
        context.prec=80
        sa=va/n;sb=vb/m;se2=sa+sb
        df=se2**2/(sa**2/(n-1)+sb**2/(m-1)) if se2 else Decimal(n+m-2)
        return _evaluate(a-b,se2.sqrt(),df,confidence_level,null_mean=Decimal(0),
            estimand='independent_mean_difference',direction=direction,n_first=n,n_second=m)


def paired(first,second,confidence_level=.95):
    a=np.asarray(first,dtype=np.float64);b=np.asarray(second,dtype=np.float64)
    if a.shape!=b.shape or a.ndim!=1:raise HTTPException(422,'Paired arrays must have the same one-dimensional shape.')
    valid=np.isfinite(a)&np.isfinite(b);a=a[valid];b=b[valid]
    if len(a)<2:raise HTTPException(422,'Paired inference needs at least two complete matched rows.')
    with localcontext() as context:
        context.prec=1100
        differences=[Decimal.from_float(float(x))-Decimal.from_float(float(y)) for x,y in zip(a,b)]
        mean=sum(differences)/len(a)
        variance=sum((x-mean)**2 for x in differences)/(len(a)-1)
    return one_sample({'n':len(a),'mean':mean,'variance':variance},0,confidence_level,
        estimand='paired_mean_difference',direction='first_minus_second')
