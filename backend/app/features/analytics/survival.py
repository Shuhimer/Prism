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
        rows=[{'time':0.,'at_risk':len(t),'events':0,'censored':0,'survival':1.,'greenwood_se':0.}]
        rows.extend({'time':float(time),'at_risk':int(n),'events':int(d),'censored':int(c-d),
                     'survival':float(s),'greenwood_se':float(s*np.sqrt(v))}
                    for time,n,d,c,s,v in zip(times,at_risk,deaths,counts,survival,variance))
        # Preserve the existing observed-time risk table; time0 is the explicit
        # plotting baseline, not an extra observed event/censor time.
        table_indices=np.linspace(1,len(rows)-1,min(1000,len(rows)-1),dtype=int)
        curve_indices=np.linspace(0,len(rows)-1,min(5000,len(rows)),dtype=int)
        censor_rows=[row for row in rows if row['censored']]
        mark_indices=np.linspace(0,len(censor_rows)-1,min(1000,len(censor_rows)),dtype=int) if censor_rows else []
        marks=[censor_rows[i] for i in mark_indices]
        scale=float(times[-1]) if times[-1]>1e100 or times[-1]<1e-100 else 1.
        def point(row):
            return {'x':row['time']/scale,'value':row['survival'],'time':row['time'],'time_text':str(row['time']),
                    'label':str(row['time']),'group':'Survival probability','at_risk':row['at_risk'],
                    'events':row['events'],'censored':row['censored']}
        result['tables']=[{'title':'Kaplan–Meier (up to 1,000 time points)','columns':list(rows[0]),'rows':[rows[i] for i in table_indices]}]
        result['plot']={'kind':'line','step':'end','x_axis_type':'value','x_label':request.target if scale==1 else f'{request.target} (×{scale:.6g})',
            'y_label':'Survival probability','value_min':0.,'value_max':1.,'time_coordinate_scale':scale,
            'data':[point(rows[i]) for i in curve_indices],
            'censor_marks':[{'x':row['time']/scale,'y':row['survival'],'time':row['time'],'time_text':str(row['time']),
                             'count':row['censored'],'at_risk':row['at_risk'],'events':row['events']} for row in marks]}
        displayed_censored=sum(row['censored'] for row in marks)
        result['survival']={'source_rows':len(frame),'used_rows':len(t),'excluded_rows':len(frame)-len(t),
            'events':int(event.sum()),'censored':int(len(t)-event.sum()),'full_time_points':len(rows)-1,
            'curve_population_points':len(rows),'baseline_included':True,
            'displayed_curve_points':len(curve_indices),'omitted_curve_points':len(rows)-len(curve_indices),
            'risk_table_rows':len(table_indices),'omitted_risk_time_points':len(rows)-1-len(table_indices),
            'censor_time_points':len(censor_rows),'displayed_censor_time_points':len(marks),
            'omitted_censor_time_points':len(censor_rows)-len(marks),'displayed_censored_rows':displayed_censored,
            'omitted_censored_rows':int(len(t)-event.sum())-displayed_censored,
            'display_thinned':len(curve_indices)<len(rows),'time_coordinate_scale':scale,
            'curve_rule':'right_continuous_step_after','tie_rule':'events_before_censoring',
            'confidence_band':'not_computed','estimation_scope':'selected_complete_cohort',
            'event_definition':'1=event; 0=right censored','extrapolation':'none beyond the last observed duration',
            'display_policy':'Full selected-cohort estimates first; deterministic endpoint-preserving curve/risk/censor-time thinning.'}
        result['notes'].append('Right-censored Kaplan–Meier starts at time0/survival1. At tied times events precede censoring; marks count genuine right-censored observations at their post-event survival. Independent censoring is an assumption, not a verified finding.')
        result['notes'].append('All estimates use the complete selected cohort. Displayed curve/risk/censor times may be thinned with explicit omissions; omitted jumps are not a complete event history. Greenwood standard error is not a confidence band; no tail extrapolation is provided.')
        return result
    if request.target in features or request.event_column in features:raise HTTPException(422,'Duration/event must not also be predictors.')
    if len(data)>20000:raise HTTPException(422,'Cox fitting is limited to 20,000 complete observations.')
    from .stable_coordinates import fit_portable
    raw=data[features].to_numpy(float)
    x,conditioning=fit_portable(raw)
    mean=conditioning['mean'];scale=conditioning['scale']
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
    result['simulation']={'version':2,'kind':'preconditioned_v2','model_kind':'cox','features':features,'target':f'Survival probability at {horizon:g}','classification':False,
        'mean':mean,'scale':scale,'preconditioning':{key:conditioning[key] for key in ('anchor','prescale')},
        'baseline':np.asarray(np.median(raw.astype(np.longdouble),axis=0),dtype=float).tolist(),
        'minimum':data[features].min().tolist(),'maximum':data[features].max().tolist(),'coef':fit.x.tolist(),'cumulative_hazard':cumulative}
    from .input_support import summarize
    result['simulation']['input_support'] = summarize(data[features])
    from .evaluation import record
    record(result, request, kind='fitted_without_validation', split='none',
           train_rows=len(data), test_rows=0, reason='No out-of-sample survival evaluation is computed.')
    result['notes'].append(f'Penalized Cox PH; Breslow ties; L2 alpha={penalty}. Hazard ratios are per standardized predictor unit. Assumes proportional hazards and non-informative right censoring; no automatic assumption test or coefficient confidence intervals. Scenarios show survival at duration {horizon:g}; beyond observed follow-up no further hazard is estimated.')
    return result
