import json
from fastapi import HTTPException
from . import supervised, forecast, association, survival, change_points
METHODS=supervised.CLASSIFIERS|{'autoregression','association_rules','kaplan_meier','cox_ph','ruptures'}


def run(frame,request,features,result):
    if request.tuning.enabled and request.method not in supervised.CLASSIFIERS|{'autoregression'}:raise HTTPException(422,'Automatic search is not supported for this method.')
    module=change_points if request.method=='ruptures' else supervised if request.method in supervised.CLASSIFIERS else forecast if request.method=='autoregression' else association if request.method=='association_rules' else survival
    try:value=module.run(frame,request,features,result)
    except (ValueError,FloatingPointError) as exc:raise HTTPException(422,'Invalid observations or parameter combination for this method.') from exc
    if len(json.dumps(value.get('simulation')))>8_000_000:raise HTTPException(422,'Scenario model exceeds 8 MB. Reduce tree count/depth or training rows.')
    return value
