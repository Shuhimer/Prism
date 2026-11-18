"""Full-source OLS: bounded affine coordinates BEFORE covariance products."""
from decimal import Decimal,localcontext
import math
import numpy as np
from fastapi import HTTPException
from ... import engine as e


def _number(value):
    number=float(value)
    status='overflow' if not math.isfinite(number) else 'underflow' if number==0 and value!=0 else 'finite'
    return (number if status=='finite' else None),status,format(value,'.40g')


def coordinate(expression,anchor,scale):
    return f'(CASE WHEN isfinite(({expression})-({e.literal(anchor)})) THEN (({expression})-({e.literal(anchor)}))/{e.literal(scale)} ELSE ({expression})/{e.literal(scale)}-({e.literal(anchor)})/{e.literal(scale)} END)'


def fit_sql(connection,source,features,target,*,minimum_rows=None,allow_constant_target=False):
    if not 1<=len(features)<=30:raise HTTPException(422,'OLS requires 1–30 numeric predictors.')
    expressions=[e.finite(name) for name in [*features,target]]
    valid=' AND '.join(f'{value} IS NOT NULL' for value in expressions)
    base=f'SELECT * FROM ({source}) WHERE {valid}'
    terms=['count(*)']+[term for x in expressions for term in [f'min({x})',f'max({x})']]
    bounds=connection.execute(f'SELECT {",".join(terms)} FROM ({base})').fetchone()
    n=int(bounds[0]);p=len(features)
    if n<(max(5,p+2) if minimum_rows is None else max(2,minimum_rows)):raise HTTPException(422,'Insufficient complete rows for OLS.')
    low=list(bounds[1::2]);high=list(bounds[2::2]);anchors=[];scales=[]
    for lo,hi in zip(low,high):
        width=hi-lo
        anchors.append(lo if math.isfinite(width) else 0.)
        scales.append(width if width>0 and math.isfinite(width) else max(abs(lo),abs(hi)) if not math.isfinite(width) else 1.)
    z=[coordinate(x,a,s) for x,a,s in zip(expressions,anchors,scales)]
    projected=f'SELECT {",".join(f"{expression} AS z{i}" for i,expression in enumerate(z))} FROM ({base})'
    moments=[f'var_pop(z{p})']+[f'covar_pop(z{i},z{p})' for i in range(p)]+[f'covar_pop(z{i},z{j})' for i in range(p) for j in range(p)]
    moment=connection.execute(f'SELECT {",".join(moments)} FROM ({projected})').fetchone()
    if moment[0] is None or moment[0]<0 or (moment[0]==0 and not allow_constant_target):raise HTTPException(422,'OLS requires a varying finite target.')
    covariance=np.array(moment[1+p:],dtype=float).reshape(p,p)
    std=np.sqrt(np.maximum(np.diag(covariance),0));active=std>0
    coefficients=np.zeros(p)
    if active.any():
        corr=covariance[np.ix_(active,active)]/np.outer(std[active],std[active])
        rhs=np.array(moment[1:1+p])[active]/std[active]
        coefficients[active]=(np.linalg.pinv(corr,hermitian=True)@rhs)/std[active]
        rank=int(np.linalg.matrix_rank(corr))
    else:rank=0
    if not np.isfinite(coefficients).all():raise HTTPException(422,'OLS coefficients are numerically unavailable in normalized coordinates.')
    # <=31*2048 exponent bins, independent of source N. Exact signed means avoid
    # reconstructing a tiny cancellation residue from an enormous anchor.
    terms=' UNION ALL '.join(f'SELECT {i} AS col,{expression} AS v FROM ({base})' for i,expression in enumerate(expressions))
    exponents=f'SELECT *,CASE WHEN v=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(v)))-54 AS INTEGER)) END AS exponent FROM ({terms})'
    sums=connection.execute(f'SELECT col,exponent,CAST(sum(CAST(CAST(v/pow(2.0,exponent) AS BIGINT) AS BIGNUM)) AS VARCHAR) FROM ({exponents}) GROUP BY col,exponent').fetchall()
    with localcontext() as context:
        context.prec=1600
        totals=[Decimal(0)]*(p+1)
        for col,exponent,coefficient in sums:totals[col]+=Decimal(coefficient)*Decimal(2)**exponent
        means=[value/n for value in totals]
        normmeans=[(mean-Decimal.from_float(a))/Decimal.from_float(s) for mean,a,s in zip(means,anchors,scales)]
        intercept=normmeans[-1]-sum(Decimal.from_float(float(beta))*mean for beta,mean in zip(coefficients,normmeans))
        rawcoef=[Decimal.from_float(float(beta))*Decimal.from_float(scales[-1])/Decimal.from_float(scale) for beta,scale in zip(coefficients,scales)]
        rawintercept=means[-1]-sum(beta*mean for beta,mean in zip(rawcoef,means))
        encodedcoef=[Decimal.from_float(float(beta))*Decimal.from_float(scales[-1]) for beta in coefficients]
        encodedintercept=Decimal.from_float(anchors[-1])+Decimal.from_float(scales[-1])*intercept
    raw=[_number(value) for value in rawcoef];inter=_number(rawintercept)
    return {'rows':n,'features':list(features),'anchors':anchors[:-1],'scales':scales[:-1],'target_anchor':anchors[-1],'target_scale':scales[-1],
        'normalized_coefficients':coefficients.tolist(),'normalized_intercept':float(intercept),'normalized_intercept_text':format(intercept,'.40g'),
        'coefficients':[v[0] for v in raw],'coefficient_statuses':[v[1] for v in raw],'coefficient_texts':[v[2] for v in raw],
        'intercept':inter[0],'intercept_status':inter[1],'intercept_text':inter[2],
        'encoded_coefficients':[_number(v)[0] for v in encodedcoef],'encoded_intercept':_number(encodedintercept)[0],
        'mean':[float(v) for v in means[:-1]],'minimum':low[:-1],'maximum':high[:-1],
        'normalized_covariance':covariance.tolist(),'rank':rank,'target_variance_normalized':float(moment[0]),
        'rank_policy':'Moore-Penrose solution of standardized normalized correlation; no ridge fallback',
        'numeric_policy':'Finite Float64 projection; per-training-column anchor/range before products; exact binary signed raw means; bounded covariance matrix; original hash holdout unchanged.'}


def prediction_sql(fit,features):
    coords=[coordinate(e.finite(name),a,s) for name,a,s in zip(features,fit['anchors'],fit['scales'])]
    normalized=e.literal(fit['normalized_intercept'])+'+'+'+'.join(f'({e.literal(beta)}*{x})' for beta,x in zip(fit['normalized_coefficients'],coords))
    anchor=e.literal(fit['target_anchor']);scale=e.literal(fit['target_scale'])
    ordinary=f'({anchor}+{scale}*({normalized}))'
    # Preserve ordinary arithmetic, regroup only an overflowing intermediate
    # product that a finite opposite-sign output anchor can cancel.
    predicted=f'(CASE WHEN isfinite({scale}*({normalized})) THEN {ordinary} ELSE {scale}*(({normalized})+{anchor}/{scale}) END)'
    # A representable raw intercept may be smaller than the normalized Float64
    # range. Preserve it at raw zero inputs rather than declaring it zero.
    if fit['normalized_intercept']==0 and Decimal(fit['normalized_intercept_text'])!=0 and fit['intercept'] is not None and all(v is not None for v in fit['coefficients']):
        raw=e.literal(fit['intercept'])+'+'+'+'.join(f'({e.literal(beta)}*{e.finite(name)})' for beta,name in zip(fit['coefficients'],features))
        predicted=f'(CASE WHEN isfinite({raw}) THEN ({raw}) ELSE {predicted} END)'
    return normalized,predicted


def hash_partition(connection,source,features,target,hyperparameters,*,reader=e.rows):
    """Same complete-cohort hash eligibility for fit and no-fit preflight."""
    values=[e.finite(name) for name in features];measured=e.finite(target)
    split=f'hash({hyperparameters.seed},{",".join(values+[measured])})%1000000'
    threshold=round(hyperparameters.test_size*1000000)
    training=f'{split}>={threshold}';testing=f'{split}<{threshold}'
    row=reader(connection,f'SELECT count(*) AS n,count(*) FILTER(WHERE {training}) AS training,count(*) FILTER(WHERE {testing}) AS testing,min({measured}) AS low,max({measured}) AS high,min({measured}) FILTER(WHERE {training}) AS training_low,max({measured}) FILTER(WHERE {training}) AS training_high FROM ({source})')[0]
    n=int(row['n']);ntrain=int(row['training']);ntest=int(row['testing'])
    holdout=n>=20 and ntrain>=len(features)+2 and ntest>=2
    varies=(row['training_low']!=row['training_high']) if holdout else (row['low']!=row['high'])
    return {'training':training,'testing':testing,'holdout':holdout,'complete_rows':n,'train_rows':ntrain if holdout else n,'test_rows':ntest if holdout else n,'training_target_varies':bool(varies)}


def run(connection,source,profile,request,*,partition_column=None):
    from ...sql_analysis import result_base,table
    from .evaluation import record,public_evaluation
    from .streamed_residual_diagnostics import build as residuals
    from .input_support import from_moments,unknown
    features=request.features;names={col['name'] for col in profile['columns'] if col['numeric']}
    if request.target not in names or request.target in features:raise HTTPException(422,'Select a separate numeric target.')
    values=[e.finite(name) for name in features];target=e.finite(request.target)
    base=f'SELECT * FROM ({source}) WHERE '+ ' AND '.join(f'{v} IS NOT NULL' for v in [*values,target])
    h=request.hyperparameters
    if partition_column is None:
        partition=hash_partition(connection,base,features,request.target,h)
        training=partition['training'];testing=partition['testing']
        n=partition['complete_rows'];ntrain=partition['train_rows'];ntest=partition['test_rows'];holdout=partition['holdout']
    else:
        training=e.ident(partition_column);testing=f'NOT {training}'
        n,ntrain,ntest=map(int,connection.execute(f'SELECT count(*),count(*) FILTER(WHERE {training}),count(*) FILTER(WHERE {testing}) FROM ({base})').fetchone())
        holdout=n>=20
    train=f'SELECT * FROM ({base})'+(f' WHERE {training}' if holdout else '')
    test=f'SELECT * FROM ({base})'+(f' WHERE {testing}' if holdout else '')
    # Global cohort minimums remain strict; an eligible native holdout keeps
    # the baseline p+2 training minimum rather than reapplying full-source5.
    training_minimum=2 if partition_column is not None and holdout else max(2,len(features)+2) if holdout else None
    fit=fit_sql(connection,train,features,request.target,minimum_rows=training_minimum,allow_constant_target=partition_column is not None and holdout)
    norm,prediction=prediction_sql(fit,features)
    y=coordinate(target,fit['target_anchor'],fit['target_scale'])
    score=connection.execute(f'SELECT avg(pow(({y})-({norm}),2)),var_pop({y}) FROM ({test})').fetchone()
    with localcontext() as context:
        context.prec=1600
        rmse=_number(Decimal.from_float(score[0]).sqrt()*Decimal.from_float(fit['target_scale']))
    r2=1-score[0]/score[1] if score[1] else None
    points=e.rows(connection,f'SELECT {target} AS x,({prediction}) AS y,1 AS size,\'예측\' AS "group" FROM ({test}) LIMIT 5000')
    rows=[{'feature':'절편','coefficient':fit['intercept'],'coefficient_status':fit['intercept_status'],'coefficient_text':fit['intercept_text']}]+[{'feature':name,'coefficient':value,'coefficient_status':status,'coefficient_text':text} for name,value,status,text in zip(features,fit['coefficients'],fit['coefficient_statuses'],fit['coefficient_texts'])]
    result=result_base(profile,request)
    result.update(used_rows=n,dropped_rows=profile['rows']-n,metrics=[{'label':'R²','value':r2},{'label':'RMSE','value':rmse[0],'status':rmse[1],'text':rmse[2]}],tables=[table('회귀 계수',rows)],plot={'kind':'scatter','x_label':f'Actual: {request.target}','y_label':f'Prediction: {request.target}','data':points},
        applied_parameters={'estimator':'OLS sufficient statistics','parameters':{'fit_intercept':True}},
        ols={'training_rows':fit['rows'],'feature_count':len(features),'rank':fit['rank'],'rank_policy':fit['rank_policy'],'numeric_policy':fit['numeric_policy']},
        notes=[fit['numeric_policy'],'Full complete-row training/evaluation sufficient statistics precede the bounded display; raw coefficient representability is explicit.'])
    if partition_column is None:
        record(result,request,kind='holdout' if holdout else 'training',split='deterministic_hash_holdout' if holdout else 'resubstitution',train_rows=ntrain if holdout else n,test_rows=ntest if holdout else n,seed=h.seed,requested_test_fraction=h.test_size,hash_algorithm='duckdb_hash_mod_1000000',reason=None if holdout else 'insufficient_hash_holdout',membership='Equal predictor/target tuples share a partition; requested fraction is approximate.')
    else:
        result['ols']['numeric_policy']=fit['numeric_policy'].replace('original hash holdout unchanged.','original random train_test_split membership unchanged.')
        result['notes'][0]=result['ols']['numeric_policy']
        record(result,request,kind='holdout' if holdout else 'training',split='random_holdout' if holdout else 'resubstitution',train_rows=ntrain if holdout else n,test_rows=ntest if holdout else n,seed=h.seed,requested_test_fraction=h.test_size,reason=None if holdout else 'fewer_than_20_complete_rows')
        result['notes'].append('Frame random holdout membership is unchanged; the Moore-Penrose solution is defined in normalized coordinates and may differ from raw-coordinate minimum-norm coefficients for non-identifiable models.')
    result['diagnostics']=residuals(connection,test,target,prediction,evaluation=public_evaluation(result['evaluation']))
    component=result['diagnostics']['residual_distribution']
    if component['receipt'].get('valid_rows')==(ntest if holdout else n):
        full_rmse=next((metric for metric in component['metrics'] if metric['label']=='RMSE'),None)
        if full_rmse and full_rmse.get('value_text') is not None:
            with localcontext() as context:
                context.prec=1600
                precise_rmse=Decimal(full_rmse['value_text'])
                r2=float(1-(precise_rmse/Decimal.from_float(fit['target_scale']))**2/Decimal.from_float(score[1])) if score[1] else None
            result['metrics']=[{'label':'R²','value':r2},{'label':'RMSE','value':full_rmse['value'],'status':full_rmse['value_status'],'text':full_rmse['value_text']}]
    if fit['encoded_intercept'] is not None and all(value is not None for value in fit['encoded_coefficients']):
        support=from_moments(fit['rows'],np.zeros(len(features)),fit['normalized_covariance'])
        if support['status']=='ready':
            support['mean']=fit['mean'];support['scale']=(np.asarray(support['scale'])*fit['scales']).tolist()
            if not np.isfinite(support['scale']).all():support=unknown('unrepresentable_raw_scale',fit['rows'],len(features))
        result['simulation']={'version':1,'kind':'linear','classification':False,'features':features,'target':request.target,'mean':fit['anchors'],'scale':fit['scales'],'baseline':fit['mean'],'minimum':fit['minimum'],'maximum':fit['maximum'],'coef':fit['encoded_coefficients'],'intercept':fit['encoded_intercept'],'input_support':support}
    else:
        result['simulation_unavailable']={'status':'unavailable','reason':'Affine raw-output parameters cannot be represented by the existing portable Float64 scenario state; the fitted normalized model and evaluation remain available.'}
    return result


def run_frame(frame,request):
    """Reuse stable SQL fit/evaluation on a bounded frame with its original split."""
    import pandas as pd
    from sklearn.model_selection import train_test_split
    features=list(request.features);target=request.target
    selected=[*features,target]
    if not features or len(features)>30 or target in features or any(name not in frame or (not pd.api.types.is_numeric_dtype(frame[name]) or pd.api.types.is_bool_dtype(frame[name])) for name in selected):
        raise HTTPException(422,'Select 1–30 numeric predictors and a separate numeric target.')
    projected=frame[selected].copy()
    values=projected.to_numpy(dtype=float,na_value=np.nan)
    positions=np.flatnonzero(np.isfinite(values).all(axis=1))
    if len(positions)<max(5,len(features)+2):raise HTTPException(422,'Insufficient complete rows for OLS.')
    if np.unique(values[positions,-1]).size<2:raise HTTPException(422,'OLS requires a varying finite target.')
    flag='__ols_training_partition'
    while flag in projected:flag='_'+flag
    projected[flag]=False
    if len(positions)>=20:
        train,_=train_test_split(positions,test_size=request.hyperparameters.test_size,random_state=request.hyperparameters.seed)
        projected.iloc[train,projected.columns.get_loc(flag)]=True
    else:
        train=positions
        projected.iloc[train,projected.columns.get_loc(flag)]=True
    with e.session() as connection:
        connection.register('__ols_bounded_frame',projected)
        source='SELECT * FROM __ols_bounded_frame'
        columns=[{'name':name,'dtype':dtype,'numeric':name in selected} for name,dtype in e.schema(connection,source).items()]
        result=run(connection,source,{'rows':len(frame),'columns':columns},request,partition_column=flag)
    if 'simulation' in result:
        # The frame scenario historically starts at TRAIN medians, unlike the
        # full-source SQL path's mean. Extended precision avoids midpoint sums
        # overflowing for finite same-sign Float64 training endpoints.
        result['simulation']['baseline']=np.median(values[train,:-1].astype(np.longdouble),axis=0).astype(float).tolist()
    return result
