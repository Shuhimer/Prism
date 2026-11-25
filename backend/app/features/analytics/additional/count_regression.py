"""Poisson log-link GLM: unscaled count responses and training-only coordinates."""
import warnings
from decimal import Decimal
import numbers
import numpy as np
import statsmodels.api as sm
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_poisson_deviance, mean_absolute_error, mean_squared_error
from ..stable_coordinates import StableStandardScaler
from ..evaluation import enforce, record
from .contracts import fail


def separated(design, y):
    """Check for a recession direction that sends only zero means to zero.

    Positive-count rows must have zero movement; zero-count rows may have
    nonpositive movement, with at least one strictly negative movement. Such
    a direction has no finite Poisson maximum-likelihood estimate.
    """
    if not np.any(y==0):return False
    positive=design[y>0]
    if not len(positive):return True
    _,singular,vectors=np.linalg.svd(positive,full_matrices=len(positive)<design.shape[1])
    tolerance=singular.max()*max(positive.shape)*np.finfo(float).eps
    rank=np.count_nonzero(singular>tolerance)
    if rank==design.shape[1]:return False
    directions=design[y==0]@vectors[rank:].T
    # Roundoff in a mathematical null space is not a separating direction.
    if np.max(np.abs(directions),initial=0)<1e-10:return False
    from scipy.optimize import linprog
    solution=linprog(directions.sum(axis=0),A_ub=directions,
                     b_ub=np.zeros(len(directions)),bounds=[(-1,1)]*directions.shape[1],method='highs')
    return bool(solution.success and solution.fun < -1e-7)


def validate(frame, request, p):
    """Cheap preflight checks use exactly the eventual training partition."""
    # Check native scalar identity before Float64 conversion: DECIMAL fractions
    # and unrepresentable HUGEINT counts must never round into valid targets.
    for value in frame[request.target]:
        if isinstance(value, (bool,np.bool_)) or not isinstance(value,(numbers.Real,Decimal)):
            fail('Poisson regression requires finite nonnegative integer counts in the target.')
        number=value if isinstance(value,Decimal) else Decimal(str(value))
        if not number.is_finite() or number<0 or number!=number.to_integral_value():
            fail('Poisson regression requires finite nonnegative integer counts in the target.')
        converted=float(value)
        if not np.isfinite(converted) or int(converted)!=int(number):
            fail('Poisson counts must be exactly representable as finite Float64 integers; native count precision would be lost. Prepare a supported count scale without silently rounding.')
    y=frame[request.target].to_numpy(dtype=float)
    train,test=train_test_split(np.arange(len(y)),test_size=p['test_size'],random_state=p['seed'])
    if not np.any(y[train]>0):fail('Poisson training counts must include a positive count; an all-zero target has no finite intercept estimate.')
    x=frame[request.features].iloc[train]
    scaled=StableStandardScaler().fit_transform(x)
    design=np.c_[np.ones(len(train)),scaled]
    if len(train)<=design.shape[1]:fail('Poisson regression needs more training rows than intercept and predictor coefficients.')
    if np.linalg.matrix_rank(design)<design.shape[1]:fail('Poisson training predictors are rank deficient; remove constant or redundant predictors.')
    if separated(design,y[train]):fail('Poisson training counts and predictors exhibit separation; remove predictors that isolate zero counts or prepare a supported cohort.')
    return train,test


def run(frame,request,p,result):
    enforce(request)
    train,test=validate(frame,request,p)
    x=frame[request.features];y=frame[request.target].to_numpy(dtype=float)
    scaler=StableStandardScaler().fit(x.iloc[train])
    design=np.c_[np.ones(len(train)),scaler.transform(x.iloc[train])]
    from statsmodels.tools.sm_exceptions import PerfectSeparationError
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            fit=sm.GLM(y[train],design,family=sm.families.Poisson()).fit(maxiter=p['max_iter'],tol=p['tolerance'])
    except PerfectSeparationError:
        fail('Poisson fitting detected perfect separation; finite identifiable coefficients are unavailable.')
    if not fit.converged:fail('Poisson fitting did not converge; increase maximum iterations or review the training cohort.')
    if np.any(y[train]==0) and any('separation' in str(w.message).lower() for w in caught):fail('Poisson fitting detected perfect separation; finite identifiable coefficients are unavailable.')
    beta=np.asarray(fit.params);cov=np.asarray(fit.cov_params())
    if not np.isfinite(beta).all() or not np.isfinite(cov).all():fail('Poisson coefficients or covariance exceed the finite numerical range.')
    if np.linalg.matrix_rank(design*np.sqrt(fit.mu)[:,None])<design.shape[1]:fail('Poisson fitted information is rank deficient; review sparse counts and redundant predictors.')
    prediction=np.asarray(fit.predict(np.c_[np.ones(len(test)),scaler.transform(x.iloc[test])]))
    if not np.isfinite(prediction).all() or (prediction<=0).any() or not np.isfinite(fit.mu).all() or (fit.mu<=0).any():
        fail('Poisson predicted means must be positive and finite; review input ranges and counts.')
    record(result,request,kind='holdout',split='random_holdout',train_rows=len(train),test_rows=len(test),seed=p['seed'],requested_test_fraction=p['test_size'])
    metrics={'Holdout mean Poisson deviance':mean_poisson_deviance(y[test],prediction),'MAE':mean_absolute_error(y[test],prediction),'RMSE':np.sqrt(mean_squared_error(y[test],prediction)),'Training Pearson dispersion':fit.pearson_chi2/fit.df_resid}
    result['metrics']=[{'label':key,'value':float(value)} for key,value in metrics.items()]
    # Transform coefficients and their covariance together back to original X units.
    # Extended precision prevents intermediate anchor/scale products overflowing.
    conditioning=scaler.preconditioning_
    prescale=np.asarray(conditioning['prescale'],dtype=np.longdouble)
    scale=np.asarray(scaler.scale_,dtype=np.longdouble)
    anchor=np.asarray(conditioning['anchor'],dtype=np.longdouble)
    transform=np.eye(len(beta),dtype=np.longdouble)
    transform[0,1:]=-(anchor/prescale+scaler.mean_)/scale
    transform[1:,1:]=np.diag((1/prescale)/scale)
    original=np.asarray(transform@beta,dtype=float)
    original_cov=np.asarray(transform@cov@transform.T,dtype=float)
    if not np.isfinite(original).all() or not np.isfinite(original_cov).all() or (np.diag(original_cov)<0).any():fail('Original-unit Poisson coefficients or uncertainty cannot be represented reliably; rescale predictors.')
    from scipy.stats import norm
    radius=norm.ppf((1+request.confidence_level)/2)*np.sqrt(np.diag(original_cov))
    low=original-radius;high=original+radius
    if not np.isfinite(low).all() or not np.isfinite(high).all():fail('Poisson coefficient intervals exceed the finite numerical range; rescale predictors.')
    with np.errstate(over='ignore',under='ignore'):
        ratios=np.exp(original);ratios_low=np.exp(low);ratios_high=np.exp(high)
    def finite(value):return float(value) if np.isfinite(value) and value!=0 else None
    rows=[{'term':name,'coefficient':float(original[i]),'ci_lower':float(low[i]),'ci_upper':float(high[i]),'mean_ratio':finite(ratios[i]),'ratio_ci_lower':finite(ratios_low[i]),'ratio_ci_upper':finite(ratios_high[i])} for i,name in enumerate(['Intercept',*request.features])]
    result['tables'].append({'title':'Poisson coefficients (original predictor units; pointwise Wald intervals)','columns':['term','coefficient','ci_lower','ci_upper','mean_ratio','ratio_ci_lower','ratio_ci_upper'],'rows':rows})
    keep=np.linspace(0,len(test)-1,min(5000,len(test)),dtype=int)
    result['plot']={'kind':'scatter','x_label':'Observed count','y_label':'Holdout predicted mean count','data':[{'x':float(y[test[i]]),'y':float(prediction[i]),'size':1,'group':'Holdout'} for i in keep]}
    result['applied_parameters']={'estimator':'statsmodels GLM Poisson (log link)','parameters':{**p,'confidence_level':request.confidence_level},'converged':True,'iterations':int(fit.fit_history['iteration'])}
    # Use the common portable preprocessing/scenario envelope with a dedicated log-link codec.
    from sklearn.pipeline import Pipeline
    from ..simulation import encode
    result['simulation']=encode(Pipeline([('scale',scaler),('model',PoissonPredictor(beta))]),x.iloc[train],request.features,request.target)
    result['notes'] += [
        'Poisson log-link GLM assumes conditionally independent counts with equal exposure and conditional variance equal to the conditional mean. Exposure/offset roles are unavailable; prepare an equal-exposure cohort.',
        'Only predictors are standardized, using training observations. Targets and predicted means remain in original count units. The holdout never fits preprocessing or coefficients.',
        'Coefficient intervals are pointwise asymptotic model-based Wald confidence intervals; mean ratios refer to a one-unit predictor increase holding other predictors fixed. They are not robust to overdispersion, simultaneous intervals, or causal effects.',
        'Training Pearson dispersion is relative to this fitted Poisson mean model, using residual degrees of freedom. Values above one can indicate overdispersion or mean-model misspecification; this is not an automatic diagnostic proof.',
        'Scenario predictions are conditional mean counts, not integer outcomes or prediction intervals. Null mean-ratio cells indicate values outside finite positive Float64 representation.',
    ]
    result['notes']+=list(dict.fromkeys(str(w.message)[:400] for w in caught if 'separation' not in str(w.message).lower()))[:5]
    return result


class PoissonPredictor:
    """Encoding adapter; no estimator or executable object is persisted."""
    def __init__(self,beta):
        self.coef_=np.asarray(beta[1:]);self.intercept_=float(beta[0]);self.count_log_link_=True
