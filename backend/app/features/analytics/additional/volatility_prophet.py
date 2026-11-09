"""Bounded real ARCH/GARCH and Prophet fits, with chronological held-out evaluation."""
import warnings
import numpy as np
import pandas as pd
from ..evaluation import record
from .forecast import _condition,_restore,_future
from .contracts import fail


def _dates(order):
    values=pd.to_datetime(order,utc=True,errors='raise').tz_localize(None)
    if values.min()<pd.Timestamp('1700-01-01') or values.max()>pd.Timestamp('2250-01-01'):fail('Prophet dates must lie between 1700 and 2250.')
    return values


def _garch(values,steps,p):
    from arch import arch_model
    scaled,anchor,scale=_condition(values)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        fitted=arch_model(scaled,mean='Constant',vol='GARCH',p=p['p'],q=p['q'],dist=p['distribution'],rescale=False).fit(disp='off',show_warning=False,options={'maxiter':p['max_iter']})
    if fitted.convergence_flag:fail('GARCH optimizer did not converge; review lags, iterations and the selected return/innovation series.')
    forecast=fitted.forecast(horizon=steps,reindex=False)
    mean=_restore(forecast.mean.iloc[-1].to_numpy(),anchor,scale)
    volatility=np.asarray(np.sqrt(forecast.variance.iloc[-1].to_numpy()).astype(np.longdouble)*scale,dtype=float)
    if not np.isfinite(volatility).all():fail('Conditional volatility exceeds finite Float64 range; rescale observations.')
    return mean,volatility,[str(item.message)[:300] for item in caught][:5]


def _prophet(values,order,future,p):
    from prophet import Prophet
    scaled,anchor,scale=_condition(values)
    model=Prophet(n_changepoints=p['changepoints'],changepoint_prior_scale=p['changepoint_prior_scale'],seasonality_prior_scale=p['seasonality_prior_scale'],weekly_seasonality=p['weekly'],yearly_seasonality=p['yearly'],daily_seasonality=p['daily'],uncertainty_samples=0)
    model.fit(pd.DataFrame({'ds':_dates(order),'y':scaled}),iter=p['max_iter'],seed=42)
    predicted=model.predict(pd.DataFrame({'ds':_dates(future)}))
    return _restore(predicted['yhat'].to_numpy(),anchor,scale),None,[]


def run(frame,request,p,result,series):
    values=series.values;order=series.native_order;n=len(values);cut=int(n*(1-p['holdout_fraction']))
    if request.method=='garch':held,_,notes=_garch(values[:cut],n-cut,p)
    else:held,_,notes=_prophet(values[:cut],order[:cut],order[cut:],p)
    delta=values[cut:].astype(np.longdouble)-held
    rmse=float(np.sqrt(np.mean(delta*delta)));mae=float(np.mean(np.abs(delta)))
    if not np.isfinite([rmse,mae]).all():fail('Holdout errors exceed Float64 range; rescale observations.')
    record(result,request,kind='holdout',split='chronological_multi_step_holdout',train_rows=cut,test_rows=n-cut,requested_test_fraction=p['holdout_fraction'])
    future,temporal=_future(order,series.receipt,p['horizon'])
    if request.method=='garch':predicted,volatility,last_notes=_garch(values,p['horizon'],p)
    else:predicted,volatility,last_notes=_prophet(values,order,future,p)
    result['metrics']=[{'label':'Chronological holdout mean RMSE','value':rmse},{'label':'Chronological holdout mean MAE','value':mae},{'label':'Fitting observations','value':n}]
    rows=[{'step':i+1,'order':str(future[i]),'prediction':float(predicted[i]),**({'conditional_standard_deviation':float(volatility[i])} if volatility is not None else {})} for i in range(p['horizon'])]
    result['tables']=[{'title':'Regular-series forecast','columns':list(rows[0]),'rows':rows}]
    def coordinate(value,index):return pd.Timestamp(value).value/1e6 if temporal else index+1
    if volatility is not None:
        data=[{'x':coordinate(future[i],n+i),'value':float(volatility[i]),'group':'Conditional volatility'} for i in range(p['horizon'])]
    else:
        keep=np.linspace(0,n-1,min(2000,n),dtype=int)
        data=[{'x':coordinate(order[i],i),'value':float(values[i]),'group':'Observed'} for i in keep]+[{'x':coordinate(future[i],n+i),'value':float(predicted[i]),'group':'Forecast'} for i in range(p['horizon'])]
    result['plot']={'kind':'multi_line','extended':True,'time_zone':series.receipt['time_zone'],'x_axis_type':'time' if temporal else 'value','x_label':'Order time' if temporal else 'Observation step','y_label':'Conditional standard deviation' if volatility is not None else request.features[0],'data':data}
    result['notes']+=notes+last_notes+['Chronological multi-step holdout fits only training data. Future output refits the selected complete regular window. No shuffled sample, missing-row deletion or source-row model artifact.']
    result['notes'].append('GARCH models the conditional variance of a constant-mean return/innovation series, not level forecasting. Select returns/residuals; mean RMSE is not a volatility-calibration score. Reported standard deviation is model-conditional, not a confidence interval.' if volatility is not None else 'Prophet uses explicit weekly/yearly/daily seasonality and trend priors. Point forecasts only: posterior uncertainty simulation is disabled; no intervals or holiday/exogenous regressors are fabricated.')
    return result
