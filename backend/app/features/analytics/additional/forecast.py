"""Actual ARIMA/SARIMA and Holt–Winters; regular contiguous windows and temporal holdout."""
import warnings
from decimal import Decimal
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from ..evaluation import record
from .contracts import fail


def _condition(values,positive=False):
    raw=np.asarray(values,dtype=np.longdouble)
    anchor=np.longdouble(0) if positive else np.median(raw)
    scale=np.max(np.abs(raw-anchor))
    if not scale or not np.isfinite(scale):fail('Forecast needs varying finite measurements in a representable range.')
    scaled=np.asarray((raw-anchor)/scale,dtype=float)
    if not np.isfinite(scaled).all() or positive and np.any(scaled<=0):fail('Positive series dynamic range cannot be represented after safe scaling; rescale the data.')
    return scaled,anchor,scale


def _restore(values,anchor,scale):
    restored=np.asarray(np.asarray(values,dtype=np.longdouble)*scale+anchor,dtype=float)
    if not np.isfinite(restored).all():fail('Forecast exceeds finite Float64 range; rescale measurements consistently.')
    return restored


def _fit(values,request,p):
    positive=request.method in {'holt_winters','ets'} and (p['trend']=='mul' or p['seasonal']=='mul' or p.get('error')=='mul')
    scaled,anchor,scale=_condition(values,positive)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        if request.method=='ets':
            from statsmodels.tsa.exponential_smoothing.ets import ETSModel
            model=ETSModel(scaled,error=p['error'],trend=None if p['trend']=='none' else p['trend'],damped_trend=p['damped_trend'],seasonal=None if p['seasonal']=='none' else p['seasonal'],seasonal_periods=p['period'] if p['seasonal']!='none' else None)
            fitted=model.fit(maxiter=p['max_iter'],disp=False)
        elif request.method=='holt_winters':
            model=ExponentialSmoothing(scaled,trend=None if p['trend']=='none' else p['trend'],
                damped_trend=p['damped_trend'],seasonal=None if p['seasonal']=='none' else p['seasonal'],
                seasonal_periods=p['period'] if p['seasonal']!='none' else None,initialization_method='estimated')
            fitted=model.fit(optimized=True,use_brute=False,minimize_kwargs={'options':{'maxiter':p['max_iter']}})
        else:
            seasonal=(p['P'],p['D'],p['Q'],p['period']) if request.method=='sarima' else (0,0,0,0)
            model=ARIMA(scaled,order=(p['p'],p['d'],p['q']),seasonal_order=seasonal,enforce_stationarity=True,enforce_invertibility=True)
            fitted=model.fit(method_kwargs={'maxiter':p['max_iter']})
    notes=list(dict.fromkeys(str(warning.message)[:400] for warning in caught))[:5]
    convergence=getattr(fitted,'mle_retvals',{}).get('converged',True)
    if convergence is False:notes.append('Forecast optimization did not converge; predictions and model-conditional intervals are provisional. Review orders and fitting window.')
    return fitted,anchor,scale,notes


def _future(order,receipt,horizon):
    last=order[-1]
    if isinstance(last,(pd.Timestamp,np.datetime64)) or hasattr(last,'year'):
        current=pd.Timestamp(last)
        if current.tzinfo is None:current=current.tz_localize('UTC')
        current=current.tz_convert(receipt['time_zone'])
        cadence=receipt['cadence'];offsets={'day':pd.DateOffset(days=1),'week':pd.DateOffset(weeks=1),'month':pd.DateOffset(months=1),'month_end':pd.offsets.MonthEnd(1),'quarter':pd.DateOffset(months=3),'year':pd.DateOffset(years=1)}
        offset=offsets.get(cadence) if receipt['grid_applied']=='calendar' else None
        if offset is None:offset=pd.Timestamp(order[-1])-pd.Timestamp(order[-2])
        values=[]
        for _ in range(horizon):current=current+offset;values.append(current.tz_convert('UTC'))
        return values,True
    a,b=order[-2:]
    step=Decimal(str(b))-Decimal(str(a));base=Decimal(str(b))
    return [base+step*(i+1) for i in range(horizon)],False


def run(frame,request,p,result,series):
    values=series.values;n=len(values);cut=int(n*(1-p['holdout_fraction']))
    fitted,anchor,scale,notes=_fit(values[:cut],request,p)
    holdout=_restore(fitted.forecast(n-cut),anchor,scale);actual=values[cut:]
    # Scale error accumulation to avoid overflow from otherwise finite coordinates.
    error=actual.astype(np.longdouble)-holdout;baseline=actual.astype(np.longdouble)-np.longdouble(values[cut-1])
    def rmse(delta):
        value=float(np.sqrt(np.mean(delta*delta)))
        if not np.isfinite(value):fail('Forecast error exceeds Float64 range; rescale measurements consistently.')
        return value
    record(result,request,kind='holdout',split='chronological_multi_step_holdout',train_rows=cut,test_rows=n-cut,requested_test_fraction=p['holdout_fraction'])
    result['metrics']=[{'label':'Chronological holdout RMSE','value':rmse(error)},{'label':'Chronological holdout MAE','value':float(np.mean(np.abs(error)))},{'label':'Last-observation baseline RMSE','value':rmse(baseline)},{'label':'Fitting observations','value':n}]
    final,anchor,scale,final_notes=_fit(values,request,p);forecast=_restore(final.forecast(p['horizon']),anchor,scale)
    lower=upper=None
    if request.method in {'arima','sarima'}:
        interval=np.asarray(final.get_forecast(p['horizon']).conf_int(alpha=1-p['interval_level']))
        lower=_restore(interval[:,0],anchor,scale);upper=_restore(interval[:,1],anchor,scale)
    future,temporal=_future(series.native_order,series.receipt,p['horizon'])
    rows=[{'step':i+1,'order':str(future[i]),'prediction':float(forecast[i]),**({'lower':float(lower[i]),'upper':float(upper[i]),'interval_level':p['interval_level']} if lower is not None else {})} for i in range(p['horizon'])]
    result['tables']=[{'title':'Regular-series forecast','columns':list(rows[0]),'rows':rows}]
    keep=np.linspace(0,n-1,min(5000,n),dtype=int)
    def coordinate(order,index):
        if temporal:
            stamp=pd.Timestamp(order)
            if stamp.tzinfo is None:stamp=stamp.tz_localize('UTC')
            return stamp.value/1e6
        return index+1
    observed=[{'x':coordinate(series.native_order[i],int(i)),'label':str(series.native_order[i]),'value':float(values[i]),'group':'Observed'} for i in keep]
    predicted=[{'x':coordinate(future[i],n+i),'label':str(future[i]),'value':float(forecast[i]),'group':'Forecast'} for i in range(p['horizon'])]
    result['plot']={'kind':'multi_line','extended':True,'time_zone':series.receipt['time_zone'],'x_axis_type':'time' if temporal else 'value','x_label':'Order time' if temporal else 'Observation step','y_label':request.features[0],'data':observed+predicted}
    result['notes']+=list(dict.fromkeys(notes+final_notes))
    result['notes']+=['Temporal holdout uses a training-only fit and a multi-step forecast with no holdout updates. Future forecasts refit on the complete selected regular window; evaluation remains the held-out model result.',
        'No random observation sample, interpolation or missing-row deletion. Earlier data may be excluded only as a declared contiguous latest window. One series only; filter independent subjects/entities first.',
        'Forecast intervals are conditional on the ARIMA model assumptions and exclude model-selection uncertainty.' if lower is not None else 'Smoothing point forecasts have no interval estimate in this implementation; uncertainty bounds are not fabricated.']
    return result
