"""Unmodified scenario reader functions extracted from baseline commit832fdb1.

Protocol compatibility fixture: never update this reader to new semantics.
Extracted body SHA256: b7cb3904735b69fe89e79bcc94639b529628c6dde2de7b915e879fc976569201
"""
import numpy as np
from scipy.special import expit, softmax
from fastapi import HTTPException


def tree_predict(tree,x):
    node=0
    for _ in range(len(tree['left'])):
        if tree['left'][node]<0:return np.asarray(tree['values'][node])
        node=tree['left'][node] if x[tree['feature'][node]]<=tree['threshold'][node] else tree['right'][node]
    raise HTTPException(422,'Invalid prediction tree.')

def predict(state, values):
    x=(np.asarray(values,dtype=float)-state['mean'])/state['scale']
    kind=state['kind']
    if kind=='linear':raw=np.asarray(state['coef'])@x+state['intercept']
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
