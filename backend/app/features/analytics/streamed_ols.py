"""Full-source OLS: bounded affine coordinates BEFORE covariance products."""
from decimal import Decimal,localcontext
import math
import numpy as np
from fastapi import HTTPException
from ... import engine as e
from . import ols_terms


def _number(value):
    number=float(value)
    status='overflow' if not math.isfinite(number) else 'underflow' if number==0 and value!=0 else 'finite'
    return (number if status=='finite' else None),status,format(value,'.40g')


def coordinate(expression,anchor,scale):
    return f'(CASE WHEN isfinite(({expression})-({e.literal(anchor)})) THEN (({expression})-({e.literal(anchor)}))/{e.literal(scale)} ELSE ({expression})/{e.literal(scale)}-({e.literal(anchor)})/{e.literal(scale)} END)'


def _bounds(lo,hi):
    width=hi-lo
    if not math.isfinite(width):
        return 0.,max(abs(lo),abs(hi))
    return lo,width if width>0 else 1.


def _aggregate(connection,query,reader):
    if reader is None:
        return connection.execute(query).fetchone()
    return tuple(reader(connection,query)[0].values())


def _training_bounds(connection,base,expressions,reader=None):
    terms=['count(*)']+[term for x in expressions for term in [f'min({x})',f'max({x})']]
    bounds=_aggregate(connection,f'SELECT {",".join(terms)} FROM ({base})',reader)
    return int(bounds[0]),list(bounds[1::2]),list(bounds[2::2])


def _center_coordinate(expression,center):
    return f'({expression}-({e.literal(center)}))'


def _project_design(connection,base,expressions,anchors,scales,pairs,center,reader=None):
    z=[coordinate(x,a,s) for x,a,s in zip(expressions,anchors,scales)]
    p=len(z)-1
    centers=[]
    if center:
        averages=','.join(f'favg({value})' for value in z[:-1])
        centers=list(_aggregate(connection,f'SELECT {averages} FROM ({base})',reader))
        z[:-1]=[_center_coordinate(value,mean) for value,mean in zip(z[:-1],centers)]
    projected=f'SELECT {",".join(f"{expression} AS z{i}" for i,expression in enumerate(z[:-1]))},{z[-1]} AS target_z FROM ({base})'
    if pairs:
        products=','.join(f'z{i}*z{j} AS z{k}' for k,(i,j) in enumerate(pairs,p))
        projected=f'SELECT *,{products} FROM ({projected})'
    return projected,centers


def _covariance_terms(indices):
    return [f'covar_pop(z{i},z{j})' for i,j in zip(*indices)]


def _covariance_matrix(size,indices,moments,*,symmetric):
    covariance=np.empty((size,size))
    covariance[indices]=moments
    if symmetric:
        covariance[indices[::-1]]=covariance[indices]
    return covariance


def fit_sql(connection,source,features,target,*,minimum_rows=None,allow_constant_target=False,hyperparameters=None):
    if not 1<=len(features)<=30:raise HTTPException(422,'OLS requires 1–30 numeric predictors.')
    configured=ols_terms.configured(hyperparameters)
    pairs=ols_terms.interaction_pairs(len(features),hyperparameters.regression_interactions) if configured else []
    selection=hyperparameters.regression_selection if configured else 'none'
    expressions=[e.finite(name) for name in [*features,target]]
    valid=' AND '.join(f'{value} IS NOT NULL' for value in expressions)
    base=f'SELECT * FROM ({source}) WHERE {valid}'
    n,low,high=_training_bounds(connection,base,expressions)
    p=len(features)
    minimum=max(5,p+2) if minimum_rows is None else max(2,minimum_rows)
    if configured:minimum=ols_terms.required_rows(p,hyperparameters,minimum)
    if n<minimum:
        raise HTTPException(422,f'The configured OLS design requires at least {minimum} complete training rows.' if configured else 'Insufficient complete rows for OLS.')
    anchors,scales=map(list,zip(*map(_bounds,low,high)))
    projected,centers=_project_design(connection,base,expressions,anchors,scales,pairs,bool(pairs and hyperparameters.regression_center_interactions))
    size=p+len(pairs)
    indices=np.triu_indices(size) if configured else tuple(np.indices((size,size)).reshape(2,-1))
    moments=['var_pop(target_z)']+[f'covar_pop(z{i},target_z)' for i in range(size)]
    moments.extend(_covariance_terms(indices))
    moments.extend(f'avg(z{k})' for k in range(p,size))
    moment=connection.execute(f'SELECT {",".join(moments)} FROM ({projected})').fetchone()
    if moment[0] is None or moment[0]<0 or (moment[0]==0 and (configured or not allow_constant_target)):
        raise HTTPException(422,'OLS requires a varying finite training target.' if configured else 'OLS requires a varying finite target.')
    covariance_end=1+size+len(indices[0])
    covariance=_covariance_matrix(size,indices,moment[1+size:covariance_end],symmetric=configured)
    if configured:
        coefficients,rank,selected,candidates,path=ols_terms.fit(covariance,np.array(moment[1:1+size]),moment[0],n,p,pairs,selection)
    else:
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
        main_means=[mean-Decimal.from_float(center) for mean,center in zip(normmeans,centers)] if centers else normmeans[:-1]
        term_means=[*main_means,*map(Decimal.from_float,moment[covariance_end:])]
        intercept=normmeans[-1]-sum(Decimal.from_float(float(beta))*mean for beta,mean in zip(coefficients,term_means))
        encodedcoef=[Decimal.from_float(float(beta))*Decimal.from_float(scales[-1]) for beta in coefficients]
        encodedintercept=Decimal.from_float(anchors[-1])+Decimal.from_float(scales[-1])*intercept
        raw_anchors=list(map(Decimal.from_float,anchors[:-1]))
        raw_scales=list(map(Decimal.from_float,scales[:-1]))
        rawcoef=[beta/scale for beta,scale in zip(encodedcoef,raw_scales)]
        raw_centers=[a+s*Decimal.from_float(center) for a,s,center in zip(raw_anchors,raw_scales,centers)]
        rawintercept=encodedintercept if centers else means[-1]-sum(beta*mean for beta,mean in zip(rawcoef,means))
        for k,(i,j) in enumerate(pairs,p):
            beta=encodedcoef[k]
            product=beta/(raw_scales[i]*raw_scales[j])
            rawcoef.append(product)
            if not centers:
                rawcoef[i]-=product*raw_anchors[j]
                rawcoef[j]-=product*raw_anchors[i]
                rawintercept+=product*raw_anchors[i]*raw_anchors[j]-beta*term_means[k]
    raw=[_number(value) for value in rawcoef];inter=_number(rawintercept)
    fit={'rows':n,'features':list(features),'anchors':anchors[:-1],'scales':scales[:-1],'target_anchor':anchors[-1],'target_scale':scales[-1],
        'normalized_coefficients':coefficients.tolist(),'normalized_intercept':float(intercept),'normalized_intercept_text':format(intercept,'.40g'),
        'coefficients':[v[0] for v in raw],'coefficient_statuses':[v[1] for v in raw],'coefficient_texts':[v[2] for v in raw],
        'intercept':inter[0],'intercept_status':inter[1],'intercept_text':inter[2],
        'encoded_coefficients':[_number(v)[0] for v in encodedcoef],'encoded_intercept':_number(encodedintercept)[0],
        'mean':[float(v) for v in means[:-1]],'minimum':low[:-1],'maximum':high[:-1],
        'normalized_covariance':covariance[:p,:p].tolist(),'rank':rank,'target_variance_normalized':float(moment[0]),
        'rank_policy':'Moore-Penrose solution of standardized normalized correlation; no ridge fallback',
        'numeric_policy':'Finite Float64 projection; per-training-column anchor/range before products; exact binary signed raw means; bounded covariance matrix; original hash holdout unchanged.'}
    if configured:
        labels=ols_terms.term_labels(features,pairs)
        fit.update(pairs=pairs,selected=selected,term_labels=labels,selection={
            'method':selection,'criterion':'BIC' if selection!='none' else None,'candidate_models':candidates,
            'candidate_terms':labels,'selected_terms':[labels[i] for i in selected],
            'selected_term_indices':selected,
            'interaction_hierarchy':'strong' if pairs else None,
            'path':[{'step':index,'added':[labels[i] for i in added],'removed':[labels[i] for i in removed],
                     'bic':bic,'delta_bic':delta} for index,(added,removed,bic,delta) in enumerate(path,1)],
        })
        fit['rank_policy']='Moore-Penrose solution of the selected standardized normalized correlation; BIC uses effective rank.'
    if centers:
        fit.update(centers=centers,interaction_centering={'method':'training_mean','means':dict(zip(features,map(float,raw_centers)))})
    return fit


def prediction_sql(fit,features):
    coords=[coordinate(e.finite(name),a,s) for name,a,s in zip(features,fit['anchors'],fit['scales'])]
    if 'centers' in fit:
        coords=[_center_coordinate(value,center) for value,center in zip(coords,fit['centers'])]
    pairs=fit.get('pairs',[])
    terms=[*coords,*(f'({coords[i]}*{coords[j]})' for i,j in pairs)]
    normalized='+'.join([e.literal(fit['normalized_intercept']),*(f'({e.literal(beta)}*{x})' for beta,x in zip(fit['normalized_coefficients'],terms) if beta!=0)])
    anchor=e.literal(fit['target_anchor']);scale=e.literal(fit['target_scale'])
    ordinary=f'({anchor}+{scale}*({normalized}))'
    # Preserve ordinary arithmetic, regroup only an overflowing intermediate
    # product that a finite opposite-sign output anchor can cancel.
    predicted=f'(CASE WHEN isfinite({scale}*({normalized})) THEN {ordinary} ELSE {scale}*(({normalized})+{anchor}/{scale}) END)'
    # A representable raw intercept may be smaller than the normalized Float64
    # range. Preserve it at raw zero inputs rather than declaring it zero.
    if not pairs and fit['normalized_intercept']==0 and Decimal(fit['normalized_intercept_text'])!=0 and fit['intercept'] is not None and all(v is not None for v in fit['coefficients']):
        raw=e.literal(fit['intercept'])+'+'+'+'.join(f'({e.literal(beta)}*{e.finite(name)})' for beta,name in zip(fit['coefficients'],features))
        predicted=f'(CASE WHEN isfinite({raw}) THEN ({raw}) ELSE {predicted} END)'
    return normalized,predicted


def hash_conditions(values,hyperparameters):
    split=f'hash({hyperparameters.seed},{",".join(values)})%1000000'
    threshold=round(hyperparameters.test_size*1000000)
    return f'{split}>={threshold}',f'{split}<{threshold}'


def hash_holdout(n,train,test,predictor_count):
    return n>=20 and train>=predictor_count+2 and test>=2


def hash_partition(connection,source,features,target,hyperparameters,*,reader=e.rows):
    """Same complete-cohort hash eligibility for fit and no-fit preflight."""
    values=[e.finite(name) for name in [*features,target]]
    measured=values[-1]
    training,testing=hash_conditions(values,hyperparameters)
    row=reader(connection,f'SELECT count(*) AS n,count(*) FILTER(WHERE {training}) AS training,count(*) FILTER(WHERE {testing}) AS testing,min({measured}) AS low,max({measured}) AS high,min({measured}) FILTER(WHERE {training}) AS training_low,max({measured}) FILTER(WHERE {training}) AS training_high FROM ({source})')[0]
    n=int(row['n']);ntrain=int(row['training']);ntest=int(row['testing'])
    holdout=hash_holdout(n,ntrain,ntest,len(features))
    varies=(row['training_low']!=row['training_high']) if holdout else (row['low']!=row['high'])
    return {'training':training,'testing':testing,'holdout':holdout,'complete_rows':n,'train_rows':ntrain if holdout else n,'test_rows':ntest if holdout else n,'training_target_varies':bool(varies)}


def _training_source(connection,source,names,frame_rows,hyperparameters):
    if frame_rows is None or frame_rows<20:
        return source
    import pyarrow as pa

    positions=frame_training_positions(np.arange(frame_rows),hyperparameters)
    connection.register('__ols_preflight_indices',pa.table({'position':positions}))
    position='__ols_preflight_position'
    lower_names={name.lower() for name in names}
    while position in lower_names:
        position='_'+position
    columns=','.join(e.ident(name) for name in names)
    return (f'SELECT numbered.* EXCLUDE ({position}) FROM '
            f'(SELECT row_number() OVER ()-1 AS {position},{columns} FROM ({source})) AS numbered '
            f'JOIN __ols_preflight_indices AS training ON numbered.{position}=training.position')


def training_design(connection,source,features,target,*,frame_rows=None,hyperparameters,reader=None):
    """Inspect the same candidate coordinates as fitting, without using target cross-moments."""
    names=[*features,target]
    expressions=[e.finite(name) for name in names]
    rows=_training_source(connection,source,names,frame_rows,hyperparameters)
    n,lows,highs=_training_bounds(connection,rows,expressions,reader)
    anchors,scales=map(list,zip(*map(_bounds,lows,highs)))
    pairs=ols_terms.interaction_pairs(len(features),hyperparameters.regression_interactions)
    center=bool(pairs and hyperparameters.regression_center_interactions)
    projected,_=_project_design(connection,rows,expressions,anchors,scales,pairs,center,reader)
    labels=ols_terms.term_labels(features,pairs)
    indices=np.triu_indices(len(labels))
    moments=_aggregate(connection,f'SELECT {",".join(_covariance_terms(indices))} FROM ({projected})',reader)
    covariance=_covariance_matrix(len(labels),indices,moments,symmetric=True)
    design=ols_terms.inspect_design(covariance,labels)
    design.update(complete_training_rows=n,target_varies=lows[-1]!=highs[-1],
        predictors_vary=any(lo!=hi for lo,hi in zip(lows[:-1],highs[:-1])),
        residual_degrees_of_freedom=n-design['rank']-1,interaction_centering='training_mean' if center else None)
    return design


def frame_training_positions(positions,hyperparameters):
    from sklearn.model_selection import train_test_split

    if len(positions)<20:return positions
    train,_=train_test_split(positions,test_size=hyperparameters.test_size,random_state=hyperparameters.seed)
    return train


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
    configured=ols_terms.configured(h)
    if configured:ols_terms.required_rows(len(features),h)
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
    fit=fit_sql(connection,train,features,request.target,minimum_rows=training_minimum,allow_constant_target=partition_column is not None and holdout,hyperparameters=h)
    norm,prediction=prediction_sql(fit,features)
    if configured:
        low,high=connection.execute(f'SELECT min({target}),max({target}) FROM ({test})').fetchone()
        eval_anchor,eval_scale=_bounds(low,high)
        y=coordinate(target,eval_anchor,eval_scale)
        eval_variance=connection.execute(f'SELECT var_pop({y}) FROM ({test})').fetchone()[0]
        rmse=(None,'unavailable',None)
        r2=None
    else:
        eval_scale=fit['target_scale']
        y=coordinate(target,fit['target_anchor'],eval_scale)
        score,eval_variance=connection.execute(f'SELECT avg(pow(({y})-({norm}),2)),var_pop({y}) FROM ({test})').fetchone()
        with localcontext() as context:
            context.prec=1600
            rmse=_number(Decimal.from_float(score).sqrt()*Decimal.from_float(eval_scale))
        r2=1-score/eval_variance if eval_variance else None
    points=e.rows(connection,f'SELECT {target} AS x,({prediction}) AS y,1 AS size,\'예측\' AS "group" FROM ({test}) LIMIT 5000')
    rows=[{'feature':'절편','coefficient':fit['intercept'],'coefficient_status':fit['intercept_status'],'coefficient_text':fit['intercept_text']}]
    terms=fit.get('term_labels',features)
    for i in fit.get('selected',range(len(features))):
        rows.append({'feature':terms[i],'coefficient':fit['coefficients'][i],'coefficient_status':fit['coefficient_statuses'][i],'coefficient_text':fit['coefficient_texts'][i]})
    result=result_base(profile,request)
    result.update(used_rows=n,dropped_rows=profile['rows']-n,metrics=[{'label':'R²','value':r2},{'label':'RMSE','value':rmse[0],'status':rmse[1],'text':rmse[2]}],tables=[table('회귀 계수',rows)],plot={'kind':'scatter','x_label':f'Actual: {request.target}','y_label':f'Prediction: {request.target}','data':points},
        applied_parameters={'estimator':'OLS sufficient statistics','parameters':{'fit_intercept':True}},
        ols={'training_rows':fit['rows'],'feature_count':len(features),'rank':fit['rank'],'rank_policy':fit['rank_policy'],'numeric_policy':fit['numeric_policy']},
        notes=[fit['numeric_policy'],'Full complete-row training/evaluation sufficient statistics precede the bounded display; raw coefficient representability is explicit.'])
    if configured:
        result['applied_parameters']['parameters'].update(regression_selection=h.regression_selection,regression_interactions=h.regression_interactions,
            regression_center_interactions='centers' in fit)
        result['ols']['term_selection']=fit['selection']
        if h.regression_selection!='none':
            result['notes'].append('Terms are selected using BIC on training observations only. Every candidate uses the complete rows defined by the original predictor list.')
            path=fit['selection']['path']
            if path:
                result['tables'].append(table('Stepwise selection path',[
                    {**step,'added':', '.join(step['added']),'removed':', '.join(step['removed'])} for step in path
                ]))
            else:
                result['notes'].append('The starting model remained selected because no candidate step improved BIC.')
        if fit['pairs']:
            if 'interaction_centering' in fit:
                result['ols']['interaction_centering']=fit['interaction_centering']
                result['notes'].append('Two-way interactions include both parent effects. Main effects and products use predictors centered at their training means. Coefficients retain the original measurement units.')
            else:
                result['notes'].append('Two-way interactions include both parent effects. The coefficient table uses original predictor units and the product of the two original predictors.')
        if fit['rank']<len(fit['selected']):
            result['notes'].append('The selected design is rank deficient. Its coefficients are one minimum-norm solution in normalized coordinates.')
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
                r2=float(1-(precise_rmse/Decimal.from_float(eval_scale))**2/Decimal.from_float(eval_variance)) if eval_variance else None
            if r2 is not None and not math.isfinite(r2):r2=None
            result['metrics']=[{'label':'R²','value':r2},{'label':'RMSE','value':full_rmse['value'],'status':full_rmse['value_status'],'text':full_rmse['value_text']}]
    representable=fit['encoded_intercept'] is not None and all(value is not None for value in fit['encoded_coefficients'])
    if configured or representable:
        support=from_moments(fit['rows'],np.zeros(len(features)),fit['normalized_covariance'])
        if support['status']=='ready':
            support['mean']=fit['mean'];support['scale']=(np.asarray(support['scale'])*fit['scales']).tolist()
            if not np.isfinite(support['scale']).all():support=unknown('unrepresentable_raw_scale',fit['rows'],len(features))
        scenario={'classification':False,'features':features,'target':request.target,'baseline':fit['mean'],
                  'minimum':fit['minimum'],'maximum':fit['maximum'],'input_support':support}
        if configured:
            from .portable_linear import parameters
            scenario.update(version=3,kind='normalized_ols',parameters=parameters(fit))
        else:
            scenario.update(version=1,kind='linear',mean=fit['anchors'],scale=fit['scales'],
                            coef=fit['encoded_coefficients'],intercept=fit['encoded_intercept'])
        result['simulation']=scenario
    else:
        result['simulation_unavailable']={'status':'unavailable','reason':'Affine raw-output parameters cannot be represented by the existing portable Float64 scenario state; the fitted normalized model and evaluation remain available.'}
    return result


def run_frame(frame,request):
    """Reuse stable SQL fit/evaluation on a bounded frame with its original split."""
    import pandas as pd
    features=list(request.features);target=request.target
    selected=[*features,target]
    if not features or len(features)>30 or target in features or any(name not in frame or (not pd.api.types.is_numeric_dtype(frame[name]) or pd.api.types.is_bool_dtype(frame[name])) for name in selected):
        raise HTTPException(422,'Select 1–30 numeric predictors and a separate numeric target.')
    projected=frame[selected].copy()
    values=projected.to_numpy(dtype=float,na_value=np.nan)
    positions=np.flatnonzero(np.isfinite(values).all(axis=1))
    h=request.hyperparameters
    configured=ols_terms.configured(h)
    minimum=ols_terms.required_rows(len(features),h) if configured else max(5,len(features)+2)
    if len(positions)<minimum:
        raise HTTPException(422,f'The configured OLS design requires at least {minimum} complete rows.' if configured else 'Insufficient complete rows for OLS.')
    if np.unique(values[positions,-1]).size<2:raise HTTPException(422,'OLS requires a varying finite target.')
    flag='__ols_training_partition'
    while flag in projected:flag='_'+flag
    projected[flag]=False
    train=frame_training_positions(positions,h)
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
