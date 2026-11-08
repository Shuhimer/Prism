"""Regularly spaced univariate autoregression; chronological evaluation."""
import numpy as np
import pandas as pd
from fastapi import HTTPException
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from .supervised import fit
from .simulation import encode


def run(frame,request,features,result):
    orders=request.order_keys
    if len(features)!=1 or not orders or len(set(orders))!=len(orders) or any(c not in frame or c in features for c in orders):raise HTTPException(422,'Select one measure and distinct order columns.')
    data=frame[orders+[features[0]]].copy()
    if data.isna().any().any() or data.duplicated(orders).any():raise HTTPException(422,'Combined order values must be unique and complete, with no missing measures.')
    for c in orders:
        if pd.api.types.is_numeric_dtype(data[c]) and not np.isfinite(data[c]).all():raise HTTPException(422,'Order values must be finite.')
    data=data.sort_values(orders,kind='stable')
    order=data[orders[0]]
    if not (pd.api.types.is_datetime64_any_dtype(order) or pd.api.types.is_numeric_dtype(order)):raise HTTPException(422,'The first order column must be numeric or temporal.')
    if len(orders)>1:
        ticks=np.arange(len(data),dtype=float);temporal=False
        result['notes'].append('Composite order uses ascending lexicographic order and observation steps, not elapsed time. Do not mix independent series; filter or aggregate them first.')
    elif pd.api.types.is_datetime64_any_dtype(order):ticks=pd.DatetimeIndex(order).as_unit('ns').asi8;temporal=True
    else:ticks=order.to_numpy(dtype=float);temporal=False
    y=data[features[0]].to_numpy(dtype=float);d=np.diff(ticks)
    if not np.isfinite(y).all() or not np.isfinite(ticks).all() or len(d)==0 or np.any(d<=0) or not np.allclose(d,d[0],rtol=1e-7,atol=1e-8):raise HTTPException(422,'Forecast requires finite, equally spaced observations; resample irregular data first.')
    h=request.hyperparameters;lags=h.lags
    if len(y)<max(40,lags*3):raise HTTPException(422,'Forecast requires at least max(40, 3 × lags) observations.')
    x=np.array([y[i-lags:i][::-1] for i in range(lags,len(y))]);target=y[lags:]
    split=int(len(x)*(1-h.test_size))
    if split<max(lags+2,request.tuning.folds+2):raise HTTPException(422,'Too few training windows for the selected lag count.')
    from .evaluation import record
    record(result, request, kind='holdout', split='chronological_one_step',
           train_rows=split, test_rows=len(x)-split, requested_test_fraction=h.test_size,
           order_column=orders[0], order_columns=orders, observation_basis='observation_steps' if len(orders)>1 else 'order_intervals', training_window_end=str(tuple(data[c].iloc[lags+split-1] for c in orders)) if len(orders)>1 else str(order.iloc[lags+split-1]),
           test_window_start=str(tuple(data[c].iloc[lags+split] for c in orders)) if len(orders)>1 else str(order.iloc[lags+split]), deployment_refit_rows=len(x))
    model=fit(Ridge(alpha=request.alpha),x[:split],target[:split],request,result,temporal=True)
    prediction=model.predict(x[split:]);baseline=x[split:,0]
    result['metrics']=[{'label':name,'value':float(value)} for name,value in {'Chronological one-step RMSE':np.sqrt(mean_squared_error(target[split:],prediction)),'Chronological one-step MAE':mean_absolute_error(target[split:],prediction),'Last-value baseline RMSE':np.sqrt(mean_squared_error(target[split:],baseline))}.items()]
    # Deployment fit uses all observed history only after evaluation is complete.
    from sklearn.base import clone
    final=clone(model).fit(x,target)
    from .estimators import record as record_estimator
    record_estimator(result,final)
    result['applied_parameters']['parameters'].update(lags=h.lags,horizon=h.horizon)
    history=y.tolist();forecast=[]
    for step in range(1,h.horizon+1):
        value=float(final.predict(np.array(history[-lags:][::-1]).reshape(1,-1))[0])
        if not np.isfinite(value):raise HTTPException(422,'Unstable recursive forecast. Reduce horizon or adjust regularization.')
        history.append(value)
        tick=ticks[-1]+step*d[0]
        forecast.append({'step':step,'order':str(pd.Timestamp(int(tick),tz=order.dt.tz)) if temporal else float(tick),'prediction':value})
    result['tables'].append({'title':'Recursive forecast','columns':['step','order','prediction'],'rows':forecast})
    result['plot']={'kind':'line','x_axis_type':'time' if temporal else 'value','x_axis_scale':True,'x_label':'Observation step' if len(orders)>1 else orders[0],'y_label':features[0],'data':[{'x':pd.Timestamp(r['order']).value/1e6 if temporal else r['order'],'label':str(r['order']),'value':r['prediction']} for r in forecast]}
    result['simulation']=encode(final,x,[f'lag_{i+1}' for i in range(lags)],features[0]) if lags<=30 else None
    result.update(used_rows=len(y),dropped_rows=0)
    result['notes'].append('Chronological holdout evaluates rolling one-step predictions with observed prior values; the displayed future forecast is recursive. Final predictor is refitted on all observed history after evaluation. No seasonality selection, prediction intervals or causal claims. Lag scenarios support up to 30 lags.')
    return result
