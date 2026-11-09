"""Pure one-sample full-rank Hotelling inference with named null coordinates."""
from decimal import Decimal,localcontext
import math
import numpy as np
from fastapi import HTTPException
from scipy.stats import f
from .mean_inference import summarize,_put


def reference_vector(features,null_mean_by_feature=None,null_mean=0):
    if len(set(features))!=len(features) or not 2<=len(features)<=30:
        raise HTTPException(422,'Hotelling requires 2–30 distinct named measurements.')
    if null_mean_by_feature is not None:
        if not isinstance(null_mean_by_feature,dict) or set(null_mean_by_feature)!=set(features):
            raise HTTPException(422,'Hotelling reference mapping must contain exactly every selected feature; partial, extra and empty mappings are invalid.')
        values=[null_mean_by_feature[name] for name in features]
    else:values=[null_mean]*len(features)
    try:
        if any(isinstance(v,bool) or not math.isfinite(float(v)) for v in values):raise ValueError()
        return [float(value) for value in values]
    except (ValueError,TypeError,OverflowError) as exc:
        raise HTTPException(422,'Every Hotelling reference mean must be finite.') from exc


def _prepare(values,features,null_mean_by_feature=None,null_mean=0):
    reference=reference_vector(features,null_mean_by_feature,null_mean)
    x=np.asarray(values,dtype=np.float64)
    if x.ndim!=2 or x.shape[1]!=len(features) or not np.isfinite(x).all():
        raise HTTPException(422,'Hotelling requires one finite Float64 complete-row matrix; no rows are dropped by the kernel.')
    n,p=x.shape
    if n<=p:raise HTTPException(422,'Hotelling requires n>p complete observations for the ordinary F reference.')
    from .stable_coordinates import standardize
    z,_,scales,_=standardize(x)
    covariance=np.cov(z,rowvar=False,ddof=1)
    eigenvalues=np.linalg.eigvalsh(covariance)
    tolerance=float(max(0,eigenvalues[-1])*p*np.finfo(float).eps)
    rank=int(np.count_nonzero(eigenvalues>tolerance))
    if rank<p:
        raise HTTPException(422,'Hotelling covariance is singular after unit-aware scaling; remove constant/linearly dependent features. No pseudoinverse or regularization is applied.')
    condition=float(eigenvalues[-1]/eigenvalues[0])
    ill_conditioned=condition>1/(128*p*np.finfo(float).eps)
    receipt={'n':n,'p':p,'rank':rank,'condition_number':condition,
        'condition_status':'ill_conditioned' if ill_conditioned else 'full_rank',
        'test_status':'unavailable_ill_conditioned' if ill_conditioned else 'computed',
        'null_source':'scalar_fallback' if null_mean_by_feature is None else 'feature_mapping',
        'coordinate_type':'float64','features':[],
        'assumptions':'Independent representative rows and multivariate normality for the ordinary full-rank Hotelling F reference.',
        'numeric_policy':'Stable unit-standardized covariance, exact named null coordinates, no pseudoinverse/shrinkage; n>p.'}
    return x,reference,scales,covariance,receipt


def validate(values,features,null_mean_by_feature=None,null_mean=0):
    """Same mapping/rank/unit checks as execution, without test/mean calculations."""
    return _prepare(values,features,null_mean_by_feature,null_mean)[4]


def evaluate(values,features,null_mean_by_feature=None,null_mean=0):
    x,reference,scales,covariance,receipt=_prepare(values,features,null_mean_by_feature,null_mean)
    n,p=x.shape
    ill_conditioned=receipt['test_status']=='unavailable_ill_conditioned'
    differences=[]
    with localcontext() as context:
        context.prec=80
        for j,name in enumerate(features):
            mean=summarize(x[:,j])['mean']
            target=Decimal.from_float(reference[j]);difference=mean-target
            row={'feature':name,'reference_mean':reference[j],'reference_mean_text':str(target)}
            _put(row,'mean',mean);_put(row,'difference',difference)
            receipt['features'].append(row);differences.append(difference/scales[j])
        _put(receipt,'df1',Decimal(p));_put(receipt,'df2',Decimal(n-p))
        if ill_conditioned:
            for key in ['statistic','f_statistic','p_value']:_put(receipt,key,None,'unavailable_ill_conditioned')
            return receipt
        magnitude=max(abs(delta) for delta in differences)
        if magnitude:
            direction=np.array([float(delta/magnitude) for delta in differences])
            quadratic=float(direction@np.linalg.solve(covariance,direction))
            if not math.isfinite(quadratic) or quadratic<0:raise HTTPException(422,'Hotelling quadratic form is numerically unavailable for this covariance.')
            t2=Decimal(n)*magnitude*magnitude*Decimal.from_float(quadratic)
        else:t2=Decimal(0)
        statistic_f=Decimal(n-p)*t2/Decimal(p*(n-1))
        probability=float(f.sf(float(statistic_f),p,n-p))
        _put(receipt,'statistic',t2);_put(receipt,'f_statistic',statistic_f)
        _put(receipt,'p_value',probability,'underflow' if probability==0 else 'finite')
    return receipt
