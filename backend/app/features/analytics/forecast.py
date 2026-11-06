"""Regularly spaced univariate autoregression; chronological evaluation."""
import numpy as np
import pandas as pd
from fastapi import HTTPException
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from .supervised import fit
from .simulation import encode


def run(frame,request,features,result):
    if len(features)!=1 or request.order_column not in frame or request.order_column in features:raise HTTPException(422,'Select one numeric measure and a distinct numeric or timestamp order column.')
    data=frame[[request.order_column,features[0]]].copy()
    if data.isna().any().any() or data[request.order_column].duplicated().any():raise HTTPException(422,'Forecasting requires unique, complete order values and no missing measures. Prepare data first.')
    data=data.sort_values(request.order_column)
    order=data.iloc[:,0]
    if pd.api.types.is_datetime64_any_dtype(order):ticks=order.astype('datetime64[ns]').astype('int64').to_numpy();temporal=True
    elif pd.api.types.is_numeric_dtype(order):ticks=order.to_numpy(dtype=float);temporal=False
    else:raise HTTPException(422,'Convert the order column to timestamps or numeric values first.')
    y=data.iloc[:,1].to_numpy(dtype=float);d=np.diff(ticks)
    if not np.isfinite(y).all() or not np.isfinite(ticks).all() or len(d)==0 or np.any(d<=0) or not np.allclose(d,d[0],rtol=1e-7,atol=1e-8):raise HTTPException(422,'Forecast requires finite, equally spaced observations; resample irregular data first.')
    h=request.hyperparameters;lags=h.lags
    if len(y)<max(40,lags*3):raise HTTPException(422,'Forecast requires at least max(40, 3 × lags) observations.')
    x=np.array([y[i-lags:i][::-1] for i in range(lags,len(y))]);target=y[lags:]
    split=int(len(x)*(1-h.test_size))
    if split<max(lags+2,request.tuning.folds+2):raise HTTPException(422,'Too few training windows for the selected lag count.')
    from .evaluation import record
    record(result, request, kind='holdout', split='chronological_one_step',
           train_rows=split, test_rows=len(x)-split, requested_test_fraction=h.test_size,
           order_column=request.order_column, training_window_end=str(order.iloc[lags+split-1]),
           test_window_start=str(order.iloc[lags+split]), deployment_refit_rows=len(x))
    model=fit(Ridge(alpha=request.alpha),x[:split],target[:split],request,result,temporal=True)
    prediction=model.predict(x[split:]);baseline=x[split:,0]
    result['metrics']=[{'label':name,'value':float(value)} for name,value in {'Chronological one-step RMSE':np.sqrt(mean_squared_error(target[split:],prediction)),'Chronological one-step MAE':mean_absolute_error(target[split:],prediction),'Last-value baseline RMSE':np.sqrt(mean_squared_error(target[split:],baseline))}.items()]
    # Deployment fit uses all observed history only after evaluation is complete.
    from sklearn.base import clone
    final=clone(model).fit(x,target)
    history=y.tolist();forecast=[]
    for step in range(1,h.horizon+1):
        value=float(final.predict(np.array(history[-lags:][::-1]).reshape(1,-1))[0])
        if not np.isfinite(value):raise HTTPException(422,'Unstable recursive forecast. Reduce horizon or adjust regularization.')
        history.append(value)
        tick=ticks[-1]+step*d[0]
        forecast.append({'step':step,'order':str(pd.Timestamp(int(tick))) if temporal else float(tick),'prediction':value})
    result['tables'].append({'title':'Recursive forecast','columns':['step','order','prediction'],'rows':forecast})
    result['plot']={'kind':'line','data':[{'label':str(r['order']),'value':r['prediction']} for r in forecast]}
    result['simulation']=encode(final,x,[f'lag_{i+1}' for i in range(lags)],features[0]) if lags<=30 else None
    result.update(used_rows=len(y),dropped_rows=0)
    result['notes'].append('Chronological holdout evaluates rolling one-step predictions with observed prior values; the displayed future forecast is recursive. Final predictor is refitted on all observed history after evaluation. No seasonality selection, prediction intervals or causal claims. Lag scenarios support up to 30 lags.')
    return result
