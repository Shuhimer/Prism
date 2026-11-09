"""Named normality/variance tests, conjugate posterior intervals and random intercepts."""
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from .contracts import fail


def _qq(frame,request,result):
    from ....analysis import AnalysisConfig
    from ..descriptive_distribution import run_frame
    result['plot']=run_frame(frame,AnalysisConfig(method='qq',features=request.features,execution_mode='exact'))['plot']


def _finite(value):
    return float(value) if np.isfinite(value) and abs(value)<=np.finfo(float).max else None


def run(frame,request,p,result):
    x=frame[request.features[0]].to_numpy(dtype=float);method=request.method
    if method=='dagostino_normality':
        from ..stable_coordinates import fit_portable
        normalized,_=fit_portable(x.reshape(-1,1))
        test=stats.normaltest(normalized[:,0])
        result['metrics']=[{'label':'D’Agostino–Pearson K²','value':float(test.statistic)},{'label':'p-value','value':float(test.pvalue)}]
        _qq(frame,request,result)
        result['notes'].append('Joint skewness/kurtosis normal-reference test. Eight finite values are the formal minimum; small-sample calibration needs caution. Large p-values do not prove normality.')
    elif method=='anderson_normality':
        from ..stable_coordinates import fit_portable
        normalized,_=fit_portable(x.reshape(-1,1))
        test=stats.anderson(normalized[:,0],dist='norm')
        result['metrics']=[{'label':'Anderson–Darling A²','value':float(test.statistic)}]
        result['tables']=[{'title':'Normal-reference critical levels','columns':['significance_percent','critical_value','reject_at_level'],'rows':[{'significance_percent':float(level),'critical_value':float(critical),'reject_at_level':bool(test.statistic>critical)} for level,critical in zip(test.significance_level,test.critical_values)]}]
        _qq(frame,request,result)
        result['notes'].append('Normal mean and variance are estimated from the selected observations. Only tabulated approximate critical levels are reported; no exact p-value or cross-feature p-value adjustment is invented.')
    elif method=='bartlett':
        parts=list(frame.groupby(request.group,sort=False,observed=True));test=stats.bartlett(*(part[request.features[0]].to_numpy(dtype=float) for _,part in parts))
        result['metrics']=[{'label':'Bartlett χ²','value':float(test.statistic)},{'label':'p-value','value':float(test.pvalue)}]
        rows=[{'group':str(label),'observations':len(part),'sample_variance':float(part[request.features[0]].var(ddof=1))} for label,part in parts]
        result['tables']=[{'title':'Group variance summary','columns':['group','observations','sample_variance'],'rows':rows}]
        result['plot']={'kind':'bar','data':[{'label':row['group'],'value':row['sample_variance']} for row in rows]}
        result['notes'].append('Bartlett assumes independent normal populations and is sensitive to nonnormality. Group labels are not evidence of randomized assignment.')
    elif method=='bayesian_mean':
        values=x.astype(np.longdouble);n=len(values);mean=values.mean();centered=values-mean
        k0=np.longdouble(p['prior_weight']);kn=k0+n;mu0=np.longdouble(p['prior_mean']);an=np.longdouble(p['prior_shape'])+np.longdouble(n)/2
        mean_n=(k0/kn)*mu0+(np.longdouble(n)/kn)*mean
        beta=np.longdouble(p['prior_scale'])+np.sum(centered*centered)/2+k0*n/(2*kn)*(mean-mu0)**2
        scale=np.sqrt(beta/(an*kn));tail=(1-p['interval_level'])/2
        lower=mean_n+np.longdouble(stats.t.ppf(tail,float(2*an)))*scale;upper=mean_n+np.longdouble(stats.t.ppf(1-tail,float(2*an)))*scale
        row={'feature':request.features[0],'observations':n,'posterior_mean':_finite(mean_n),'credible_lower':_finite(lower),'credible_upper':_finite(upper),'credible_level':p['interval_level'],'prior_mean':p['prior_mean'],'prior_weight':p['prior_weight'],'posterior_degrees_of_freedom':float(2*an),'numeric_status':'finite' if all(_finite(value) is not None for value in [mean_n,lower,upper]) else 'unavailable_numeric_range'}
        result['metrics']=[{'label':'Posterior mean','value':row['posterior_mean']},{'label':'Credible interval lower','value':row['credible_lower']},{'label':'Credible interval upper','value':row['credible_upper']}]
        result['tables']=[{'title':'Normal–inverse-gamma posterior','columns':list(row),'rows':[row]}]
        scale=max(float(np.max(np.abs(x))),1.)
        counts,edges=np.histogram(x/scale,bins=20)
        result['plot']={'kind':'bar','x_label':'Measured value bins','y_label':'Observations','data':[{'label':f'{np.longdouble(edges[i])*scale:.5g}–{np.longdouble(edges[i+1])*scale:.5g}','value':int(count)} for i,count in enumerate(counts)]}
        result['notes'].append('Independent normal observations with a normal–inverse-gamma prior. The Student-t interval is a pointwise Bayesian posterior interval for the mean, not a p-value or simultaneous frequentist interval. Review sensitivity to prior settings.')
        if row['numeric_status']!='finite':result['notes'].append('Some posterior coordinates exceed finite Float64 range and remain unavailable; rescale the data and prior consistently.')
    else:
        import statsmodels.api as sm
        from ..stable_coordinates import fit_portable
        covariates,_=fit_portable(frame[request.features].to_numpy(dtype=float))
        target,target_scale=fit_portable(frame[[request.target]].to_numpy(dtype=float))
        design=sm.add_constant(covariates,has_constant='add')
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            model=sm.MixedLM(target[:,0],design,groups=frame[request.group].astype(str).to_numpy())
            fitted=model.fit(reml=True,method='lbfgs',maxiter=p['max_iter'],disp=False)
        if not fitted.converged:fail('Mixed-model fitting did not converge; simplify predictors/group structure or change iteration limits.')
        ci=np.asarray(fitted.conf_int())[:design.shape[1]];names=['Intercept',*request.features]
        rows=[{'term':name,'coefficient':float(fitted.fe_params[i]),'standard_error':float(fitted.bse_fe[i]),'p_value':float(fitted.pvalues[i]),'ci_lower':float(ci[i,0]),'ci_upper':float(ci[i,1])} for i,name in enumerate(names)]
        if not all(np.isfinite(value) for row in rows for key,value in row.items() if key!='term'):fail('Mixed-model inference is numerically singular; simplify predictors or groups.')
        variance=float(np.asarray(fitted.cov_re)[0,0])
        result['metrics']=[{'label':'Groups','value':int(frame[request.group].nunique())},{'label':'Random intercept variance (standardized target)','value':variance},{'label':'Residual variance (standardized target)','value':float(fitted.scale)},{'label':'Log likelihood','value':float(fitted.llf)}]
        result['tables']=[{'title':'Standardized fixed effects (random intercept model)','columns':list(rows[0]),'rows':rows}]
        observed=target[:,0];prediction=np.asarray(fitted.fittedvalues);keep=np.linspace(0,len(frame)-1,min(5000,len(frame)),dtype=int)
        result['plot']={'kind':'scatter','x_label':'Observed standardized target','y_label':'Conditional fitted standardized target','data':[{'x':float(observed[i]),'y':float(prediction[i]),'size':1,'group':str(frame[request.group].iloc[i])} for i in keep]}
        result['notes']+=['REML linear mixed model with a group random intercept only. Predictors and target are standardized; coefficients, variances and intervals use those fitted units. Conditional in-sample fit is not held-out predictive performance or a causal effect.',*[str(warning.message)[:400] for warning in caught][:5]]
    return result
