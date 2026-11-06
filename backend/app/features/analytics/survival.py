"""Right-censored Kaplan–Meier and regularized Cox PH with Breslow ties."""
import numpy as np
from scipy.optimize import minimize
from fastapi import HTTPException


def run(frame,request,features,result):
    if request.target not in frame or request.event_column not in frame or request.target==request.event_column:raise HTTPException(422,'Select distinct duration and event columns (event 1, censored 0).')
    cols=list(dict.fromkeys([request.target,request.event_column]+(features if request.method=='cox_ph' else [])))
    data=frame[cols].replace([np.inf,-np.inf],np.nan).dropna().sort_values(request.target)
    try:t=data[request.target].to_numpy(float);event=data[request.event_column].to_numpy(float)
    except (ValueError,TypeError) as exc:raise HTTPException(422,'Duration and event must be numeric.') from exc
    if len(data)<5 or np.any(t<=0) or not np.isin(event,[0,1]).all() or event.sum()<2:raise HTTPException(422,'Survival requires positive durations, binary events, 5 complete rows and 2 events.')
    times,start,counts=np.unique(t,return_index=True,return_counts=True)
    deaths=np.add.reduceat(event,start);at_risk=len(t)-start
    result.update(used_rows=len(data),dropped_rows=len(frame)-len(data))
    result['metrics']=[{'label':'Events','value':int(event.sum())},{'label':'Right censored','value':int(len(event)-event.sum())}]
    if request.method=='kaplan_meier':
        survival=np.cumprod(1-deaths/at_risk)
        variance=np.cumsum(np.divide(deaths,at_risk*(at_risk-deaths),out=np.zeros_like(deaths),where=at_risk>deaths))
        rows=[{'time':float(time),'at_risk':int(n),'events':int(d),'survival':float(s),'greenwood_se':float(s*np.sqrt(v))} for time,n,d,s,v in zip(times,at_risk,deaths,survival,variance)]
        idx=np.linspace(0,len(rows)-1,min(1000,len(rows)),dtype=int)
        result['tables']=[{'title':'Kaplan–Meier (up to 1,000 time points)','columns':list(rows[0]),'rows':[rows[i] for i in idx]}]
        result['plot']={'kind':'scatter','data':[{'x':r['time'],'y':r['survival'],'group':'Survival probability','size':1} for r in (rows[i] for i in np.linspace(0,len(rows)-1,min(5000,len(rows)),dtype=int))]}
        if len(rows)>5000:result['notes'].append('The survival plot shows up to 5,000 points across the complete follow-up interval; estimation uses all selected observations.')
        result['notes'].append('Right-censored Kaplan–Meier. At a tied time, events are processed before censoring. Greenwood standard error; points are survival estimates, not a fitted continuous trend.')
        return result
    if request.target in features or request.event_column in features:raise HTTPException(422,'Duration/event must not also be predictors.')
    if len(data)>20000:raise HTTPException(422,'Cox fitting is limited to 20,000 complete observations.')
    x=data[features].to_numpy(float);mean=x.mean(axis=0);scale=x.std(axis=0);scale[scale==0]=1;x=(x-mean)/scale
    events_x=(x*event[:,None]).sum(axis=0);penalty=request.alpha
    def objective(beta):
        eta=x@beta;shift=float(eta.max());weights=np.exp(eta-shift)
        risk=np.cumsum(weights[::-1])[::-1][start]
        risk_x=np.cumsum((weights[:,None]*x)[::-1],axis=0)[::-1][start]
        loss=-(event@eta-np.sum(deaths*(np.log(np.maximum(risk,1e-300))+shift)))+penalty*np.dot(beta,beta)/2
        grad=-events_x+np.sum(deaths[:,None]*risk_x/np.maximum(risk[:,None],1e-300),axis=0)+penalty*beta
        return loss,grad
    result['applied_parameters']={'estimator':'CoxPH (Breslow)','parameters':{'alpha':request.alpha,'max_iter':request.hyperparameters.max_iter,'survival_time':request.hyperparameters.survival_time}}
    fit=minimize(objective,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':request.hyperparameters.max_iter,'maxls':40})
    if not fit.success or not np.isfinite(fit.x).all():raise HTTPException(422,'Cox model did not converge. Increase regularization or simplify predictors.')
    eta=x@fit.x;shift=float(eta.max());risk=np.cumsum(np.exp(eta-shift)[::-1])[::-1][start]
    increments=deaths*np.exp(-shift)/np.maximum(risk,1e-300);horizon=request.hyperparameters.survival_time
    cumulative=float(increments[times<=horizon].sum())
    result['tables']=[{'title':'Cox PH coefficients (standardized predictors)','columns':['feature','coefficient','hazard_ratio'],'rows':[{'feature':name,'coefficient':float(b),'hazard_ratio':float(np.exp(b))} for name,b in zip(features,fit.x)]}]
    result['simulation']={'version':1,'kind':'cox','features':features,'target':f'Survival probability at {horizon:g}','classification':False,'mean':mean.tolist(),'scale':scale.tolist(),'baseline':np.median(data[features].to_numpy(float),axis=0).tolist(),'minimum':data[features].min().tolist(),'maximum':data[features].max().tolist(),'coef':fit.x.tolist(),'cumulative_hazard':cumulative}
    from .input_support import summarize
    result['simulation']['input_support'] = summarize(data[features])
    from .evaluation import record
    record(result, request, kind='fitted_without_validation', split='none',
           train_rows=len(data), test_rows=0, reason='No out-of-sample survival evaluation is computed.')
    result['notes'].append(f'Penalized Cox PH; Breslow ties; L2 alpha={penalty}. Hazard ratios are per standardized predictor unit. Assumes proportional hazards and non-informative right censoring; no automatic assumption test or coefficient confidence intervals. Scenarios show survival at duration {horizon:g}; beyond observed follow-up no further hazard is estimated.')
    return result
