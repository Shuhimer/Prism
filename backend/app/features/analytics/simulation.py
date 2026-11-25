"""Safe, data-only prediction state. Never load pickle or execute model code."""
import numpy as np
from scipy.special import expit, softmax
from fastapi import HTTPException
from pydantic import BaseModel, Field, FiniteFloat, ConfigDict
from typing import Literal


def tree_state(tree, classification=False):
    values=tree.value[:,0,:] if classification else tree.value[:,0,0]
    if classification:values=values/np.maximum(values.sum(axis=1,keepdims=True),1e-300)
    return {'left':tree.children_left.tolist(),'right':tree.children_right.tolist(),'feature':tree.feature.tolist(),'threshold':tree.threshold.tolist(),'values':values.tolist()}


def encode(pipeline, x, features, target, classification=False):
    scaler,model=pipeline.steps[0][1],pipeline.steps[-1][1]
    raw=np.asarray(x,dtype=float)
    state={'version':1,'features':features,'target':target,'mean':scaler.mean_.tolist(),'scale':scaler.scale_.tolist(),
        'baseline':np.asarray(np.median(raw.astype(np.longdouble),axis=0),dtype=float).tolist(),
        'minimum':np.min(raw,axis=0).tolist(),'maximum':np.max(raw,axis=0).tolist(),'classification':classification}
    if hasattr(scaler,'preconditioning_'):
        state['preconditioning']={key:list(scaler.preconditioning_[key]) for key in ('anchor','prescale')}
    from .input_support import summarize
    state['input_support'] = summarize(x)
    if classification:state['classes']=model.classes_.tolist()
    if hasattr(model,'_predictors'):
        trees=[]
        for stage in model._predictors:
            group=[]
            for predictor in stage:
                nodes=predictor.nodes
                group.append({'left':np.where(nodes['is_leaf'],-1,nodes['left'].astype('int64')).tolist(),'right':nodes['right'].tolist(),'feature':nodes['feature_idx'].tolist(),'threshold':nodes['num_threshold'].tolist(),'values':nodes['value'].tolist()})
            trees.append(group)
        state.update(kind='histogram',trees=trees,intercept=model._baseline_prediction.tolist())
    elif hasattr(model,'estimators_'):
        state.update(kind='forest',trees=[tree_state(t.tree_,classification) for t in model.estimators_])
    elif hasattr(model,'tree_'):
        state.update(kind='forest',trees=[tree_state(model.tree_,classification)])
    elif model.__class__.__name__ in {'Pipeline','GaussianNB','KNeighborsClassifier','KNeighborsRegressor','SVC','XGBClassifier','XGBRegressor','LGBMClassifier','LGBMRegressor','CatBoostClassifier','CatBoostRegressor','EncodedTargetClassifier'}:
        from .additional.scenarios import encode_model
        additional=encode_model(model,classification)
        if additional is None:raise HTTPException(422,'This predictor has no supported data-only scenario codec.')
        state.update(additional)
    elif hasattr(model,'support_vectors_'):
        state.update(kind='svr',vectors=model.support_vectors_.tolist(),dual=model.dual_coef_[0].tolist(),gamma=float(model._gamma),intercept=float(model.intercept_[0]),kernel=model.kernel,degree=int(model.degree),coef0=float(model.coef0))
    elif getattr(model,'count_log_link_',False):
        state.update(kind='poisson',coef=model.coef_.tolist(),intercept=model.intercept_)
    elif hasattr(model,'coef_'):
        # Derive the affine map through predict for PLS, including internal centering.
        if model.__class__.__name__=='PLSRegression':
            zero=np.zeros((1,len(features)));intercept=float(model.predict(zero).ravel()[0]);coef=(model.predict(np.eye(len(features))).ravel()-intercept).tolist()
        else:coef=np.asarray(model.coef_).tolist();intercept=np.asarray(model.intercept_).tolist()
        state.update(kind='linear',coef=coef,intercept=intercept)
    else:raise HTTPException(422,'This predictor cannot be represented safely for scenarios.')
    if 'preconditioning' in state:
        state.update(version=2,model_kind=state['kind'],kind='preconditioned_v2')
    import json
    if len(json.dumps(state))>8_000_000:raise HTTPException(422, 'Scenario state exceeds 8 MB. Reduce tree count/depth or training rows.')
    return state


def tree_predict(tree,x):
    node=0
    for _ in range(len(tree['left'])):
        if tree['left'][node]<0:return np.asarray(tree['values'][node])
        node=tree['left'][node] if x[tree['feature'][node]]<=tree['threshold'][node] else tree['right'][node]
    raise HTTPException(422,'Invalid prediction tree.')


def predict(state, values):
    kind=state.get('kind')
    if kind=='normalized_ols':
        from .portable_linear import predict as predict_ols
        raw=np.asarray(values,dtype=float)
        if state.get('version')!=3 or raw.shape!=(len(state['features']),) or not np.isfinite(raw).all():
            raise HTTPException(422,'Invalid normalized OLS scenario state or predictor values.')
        return {'prediction':float(predict_ols(state.get('parameters'),raw.reshape(1,-1))[0])}
    if kind=='preconditioned_v2':
        if state.get('version')!=2 or state.get('model_kind') not in {'linear','forest','histogram','svr','cox','spline','polynomial','gaussian_nb','knn','svc','boosted','catboost_numeric','poisson'} or 'preconditioning' not in state:
            raise HTTPException(422,'Invalid preconditioned scenario protocol.')
        kind=state['model_kind']
        from .stable_coordinates import transform_portable
        conditioning=state['preconditioning']
        if not isinstance(conditioning,dict):raise HTTPException(422,'Invalid portable preprocessing state.')
        raw=np.asarray(values,dtype=float)
        if raw.shape!=(len(state['features']),):raise HTTPException(422,'Scenario coordinates must match recorded features.')
        x=transform_portable(raw.reshape(1,-1),{**conditioning,'mean':state['mean'],'scale':state['scale']})[0]
    else:
        if state.get('version') not in (None,1) or 'preconditioning' in state:
            raise HTTPException(422,'Unsupported scenario protocol; preconditioned states require version2 and their explicit model wrapper.')
        x=(np.asarray(values,dtype=float)-state['mean'])/state['scale']
    if kind in {'spline','polynomial','gaussian_nb','knn','svc','boosted','catboost_numeric','poisson'}:
        from .additional.scenarios import predict as additional_predict
        result=additional_predict({**state,'kind':kind},x,kind)
        if any(not np.isfinite(value) for value in result.get('probabilities',{}).values()) or isinstance(result['prediction'],float) and not np.isfinite(result['prediction']):
            raise HTTPException(422,'Scenario produces nonfinite predictions; use values closer to training support.')
        return result
    if kind=='linear':
        from .finite_affine import dot
        raw=dot(x,state['coef'],state['intercept'])
    elif kind=='forest':raw=np.mean([tree_predict(t,x.astype(np.float32)) for t in state['trees']],axis=0)
    elif kind=='histogram':raw=np.asarray(state['intercept']).ravel()+np.sum([[tree_predict(t,x) for t in stage] for stage in state['trees']],axis=0)
    elif kind=='svr':
        vectors=np.asarray(state['vectors']);kernel=state.get('kernel','rbf')
        with np.errstate(over='ignore',invalid='ignore'):
            dot=vectors@x
            if kernel=='rbf':weights=np.exp(-state['gamma']*np.sum((vectors-x)**2,axis=1))
            elif kernel=='linear':weights=dot
            elif kernel=='poly':weights=(state['gamma']*dot+state.get('coef0',0))**state.get('degree',3)
            elif kernel=='sigmoid':weights=np.tanh(state['gamma']*dot+state.get('coef0',0))
            else:raise HTTPException(422,'Unsupported SVR scenario kernel.')
            raw=np.dot(weights,state['dual'])+state['intercept']
    elif kind=='cox':
        risk=float(np.exp(np.clip(np.asarray(state['coef'])@x,-40,40)))
        return {'prediction':float(np.exp(-state['cumulative_hazard']*risk)),'relative_risk':risk}
    else:raise HTTPException(422,'Unsupported scenario model.')
    if not np.isfinite(np.asarray(raw,dtype=float)).all():raise HTTPException(422,'Scenario produces nonfinite predictions. Reduce the input range or adjust model parameters.')
    if state['classification']:
        if kind=='forest':prob=np.asarray(raw)
        elif len(state['classes'])==2:
            positive=float(expit(np.ravel(raw)[0]));prob=np.array([1-positive,positive])
        else:prob=softmax(raw)
        return {'prediction':state['classes'][int(np.argmax(prob))],'probabilities':dict(zip(state['classes'],map(float,prob)))}
    return {'prediction':float(np.ravel(raw)[0])}


class SurfaceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    x: str
    y: str
    x_lower: FiniteFloat
    x_upper: FiniteFloat
    y_lower: FiniteFloat
    y_upper: FiniteFloat
    points: int = Field(11, ge=2, le=21)
    class_label: str | None = None
    display: Literal['heatmap', 'surface'] = 'heatmap'
    rotation: FiniteFloat = Field(35, ge=0, le=360)
    elevation: FiniteFloat = Field(35, ge=15, le=75)


class ScenarioRequest(BaseModel):
    surface: SurfaceRequest | None = None
    values: dict[str, FiniteFloat] = Field(max_length=30)
    vary: str = ''
    lower: FiniteFloat | None = None
    upper: FiniteFloat | None = None
    points: int = Field(11,ge=2,le=51)


def simulate(state, request):
    if not state:raise HTTPException(422,'This run has no predictor for scenarios.')
    features=state['features']
    if set(request.values)!=set(features):raise HTTPException(422,'Supply exactly the recorded predictor columns.')
    values=[request.values[k] for k in features]
    from .input_support import diagnose, NOTE
    def row(v):
        result=predict(state,v)
        result['joint_support'] = diagnose(state.get('input_support'), v)
        if isinstance(result['prediction'],float) and not np.isfinite(result['prediction']):raise HTTPException(422,'Prediction overflow. Use finite values closer to the training range.')
        if any(not np.isfinite(v) for v in result.get('probabilities',{}).values()):raise HTTPException(422,'Non-finite class probabilities. Use inputs closer to the training range.')
        return result
    result={'baseline':row(state['baseline']),'scenario':row(values),'baseline_values':dict(zip(features,state['baseline'])),'outside_training_range':[f for i,f in enumerate(features) if not state['minimum'][i]<=values[i]<=state['maximum'][i]],'curve':[],'notes':['Model prediction sensitivity only; not a causal effect. Other predictors are held fixed. Correlated or extrapolated inputs may be unrealistic.']}
    result['notes'].append(NOTE)
    if request.vary:
        if request.vary not in features or request.lower is None or request.upper is None or request.lower>=request.upper:raise HTTPException(422,'Choose a predictor and an increasing finite range.')
        i=features.index(request.vary)
        for value in np.linspace(request.lower,request.upper,request.points):
            varied=values.copy();varied[i]=float(value)
            result['curve'].append({'input':float(value),**row(varied),'extrapolated':not state['minimum'][i]<=value<=state['maximum'][i]})
    if request.surface:
        from .response_surface import evaluate
        result['surface'] = evaluate(state, request.surface, values, row)
    return result
