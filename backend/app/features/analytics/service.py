import json
from fastapi import HTTPException
from . import supervised, forecast, association, survival, change_points
METHODS=supervised.CLASSIFIERS|{'autoregression','association_rules','kaplan_meier','cox_ph','ruptures','gaussian_mixture','ks_2samp','agglomerative_clustering','bootstrap_mean_ci','hdbscan'}


def run(frame,request,features,result):
    if request.tuning.enabled and request.method not in supervised.CLASSIFIERS|{'autoregression'}:raise HTTPException(422,'Automatic search is not supported for this method.')
    if request.method=='hdbscan':
        from . import density_hierarchy
        return density_hierarchy.run(frame,request,features,result)
    if request.method=='bootstrap_mean_ci':
        from . import bootstrap_mean
        return bootstrap_mean.run(frame,request,features,result)
    if request.method=='agglomerative_clustering':
        from . import agglomerative
        return agglomerative.run(frame,request,features,result)
    if request.method=='ks_2samp':
        from . import ks_two_sample
        return ks_two_sample.run(frame,request,features,result)
    if request.method=='gaussian_mixture':
        from . import gaussian_mixture
        return gaussian_mixture.run(frame,request,features,result)
    module=change_points if request.method=='ruptures' else supervised if request.method in supervised.CLASSIFIERS else forecast if request.method=='autoregression' else association if request.method=='association_rules' else survival
    try:value=module.run(frame,request,features,result)
    except (ValueError,FloatingPointError) as exc:raise HTTPException(422,'Invalid observations or parameter combination for this method.') from exc
    if len(json.dumps(value.get('simulation')))>8_000_000:raise HTTPException(422,'Scenario model exceeds 8 MB. Reduce tree count/depth or training rows.')
    return value
