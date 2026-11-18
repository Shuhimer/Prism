"""Safe numeric prediction state for additional sklearn estimators; no pickle."""
import numpy as np
from scipy.special import expit,softmax

KINDS=frozenset({'spline','polynomial','gaussian_nb','knn','svc','boosted','catboost_numeric','poisson'})


def encode_model(model,classification):
    name=type(model).__name__
    if name.startswith(('XGB','LGBM','CatBoost')) or name=='EncodedTargetClassifier':
        from .boosting import encode
        return encode(model,len(getattr(model,'feature_names_in_',[])) or model.n_features_in_)
    if name=='Pipeline' and 'spline' in model.named_steps:
        spline=model.named_steps['spline']
        return {'kind':'spline','splines':[{'t':basis.t.tolist(),'c':basis.c.tolist(),'k':basis.k} for basis in spline.bsplines_],'coef':model.named_steps['regression'].coef_.tolist(),'intercept':float(model.named_steps['regression'].intercept_)}
    if name=='Pipeline' and 'polynomial' in model.named_steps:
        return {'kind':'polynomial','powers':model.named_steps['polynomial'].powers_.tolist(),
                'coef':model.named_steps['regression'].coef_.tolist(),'intercept':float(model.named_steps['regression'].intercept_)}
    if name=='GaussianNB':
        return {'kind':'gaussian_nb','theta':model.theta_.tolist(),'variance':model.var_.tolist(),'prior':model.class_prior_.tolist()}
    if name in {'KNeighborsClassifier','KNeighborsRegressor'}:
        return {'kind':'knn','training':model._fit_X.tolist(),'responses':model._y.tolist(),'neighbors':model.n_neighbors,
                'weights':model.weights,'metric':model.metric}
    if name=='SVC':
        return {'kind':'svc','vectors':model.support_vectors_.tolist(),'dual':model._dual_coef_.tolist(),
                'intercepts':model._intercept_.tolist(),'support_counts':model._n_support.tolist(),
                'prob_a':model.probA_.tolist(),'prob_b':model.probB_.tolist(),'kernel':model.kernel,
                'gamma':float(model._gamma),'degree':int(model.degree),'coef0':float(model.coef0)}
    return None


def _kernel(state,x):
    vectors=np.asarray(state['vectors']);dot=vectors@x
    if state['kernel']=='linear':return dot
    if state['kernel']=='rbf':return np.exp(-state['gamma']*np.sum((vectors-x)**2,axis=1))
    return (state['gamma']*dot+state['coef0'])**state['degree']


def _couple(r):
    # Wu-Lin-Weng pairwise coupling, the same algorithm used by libsvm.
    k=len(r);p=np.full(k,1/k);q=-r.T*r
    np.fill_diagonal(q,np.sum(r*r,axis=0))
    for _ in range(max(100,k)):
        qp=q@p;pqp=float(p@qp)
        if np.max(np.abs(qp-pqp))<.005/k:break
        for t in range(k):
            diff=(-qp[t]+pqp)/q[t,t]
            p[t]+=diff
            pqp=(pqp+diff*(diff*q[t,t]+2*qp[t]))/(1+diff)**2
            qp=(qp+diff*q[:,t])/(1+diff);p/=1+diff
    return p/p.sum()


def predict(state,x,kind):
    if kind=='poisson':
        from ..finite_affine import dot
        with np.errstate(over='ignore',under='ignore',invalid='ignore'):
            mean=float(np.exp(dot(x,state['coef'],state['intercept'])))
        if not np.isfinite(mean) or mean<=0:
            from fastapi import HTTPException
            raise HTTPException(422,'Poisson scenario mean exceeds the positive finite numerical range; use values closer to training support.')
        return {'prediction':mean}
    if kind in {'boosted','catboost_numeric'}:
        from .boosting import predict_raw
        raw=predict_raw(state,x)
        if not state['classification']:return {'prediction':float(raw[0])}
        probability=np.array([1-expit(raw[0]),expit(raw[0])]) if len(state['classes'])==2 else softmax(raw)
        return {'prediction':state['classes'][int(np.argmax(probability))],'probabilities':dict(zip(state['classes'],map(float,probability)))}
    if kind=='spline':
        from scipy.interpolate import BSpline
        from ..finite_affine import dot
        basis=[]
        for i,spec in enumerate(state['splines']):
            value=np.clip(x[i],spec['t'][spec['k']],spec['t'][-spec['k']-1])
            basis.extend(BSpline(spec['t'],np.asarray(spec['c']),spec['k'])(value)[:-1])
        return {'prediction':float(dot(basis,state['coef'],state['intercept']))}
    if kind=='polynomial':
        from ..finite_affine import dot
        transformed=np.prod(np.power(x,np.asarray(state['powers'])),axis=1)
        return {'prediction':float(dot(transformed,state['coef'],state['intercept']))}
    if kind=='gaussian_nb':
        variance=np.asarray(state['variance']);theta=np.asarray(state['theta'])
        scores=np.log(state['prior'])-.5*np.sum(np.log(2*np.pi*variance)+(x-theta)**2/variance,axis=1)
        probability=softmax(scores);index=int(np.argmax(probability))
    elif kind=='knn':
        # A fixed trusted estimator is reconstructed from bounded numeric arrays,
        # retaining sklearn's native neighbor/tie/weight semantics.
        from sklearn.neighbors import KNeighborsClassifier,KNeighborsRegressor
        cls=KNeighborsClassifier if state['classification'] else KNeighborsRegressor
        model=cls(n_neighbors=state['neighbors'],weights=state['weights'],metric=state['metric'],algorithm='brute',n_jobs=1)
        model.fit(np.asarray(state['training']),np.asarray(state['responses']))
        value=model.predict(x.reshape(1,-1))[0]
        if not state['classification']:return {'prediction':float(value)}
        probability=np.zeros(len(state['classes']));probability[model.classes_.astype(int)]=model.predict_proba(x.reshape(1,-1))[0]
        index=int(value)
    elif kind=='svc':
        kernel=_kernel(state,x);dual=np.asarray(state['dual']);counts=state['support_counts'];starts=np.r_[0,np.cumsum(counts)]
        k=len(counts);r=np.zeros((k,k));votes=np.zeros(k);pair=0
        for i in range(k):
            for j in range(i+1,k):
                decision=float(dual[j-1,starts[i]:starts[i+1]]@kernel[starts[i]:starts[i+1]]+
                    dual[i,starts[j]:starts[j+1]]@kernel[starts[j]:starts[j+1]]+state['intercepts'][pair])
                votes[i if decision>0 else j]+=1
                r[i,j]=np.clip(expit(-(state['prob_a'][pair]*decision+state['prob_b'][pair])),1e-7,1-1e-7);r[j,i]=1-r[i,j];pair+=1
        probability=np.array([r[0,1],r[1,0]]) if k==2 else _couple(r)
        index=int(np.argmax(votes))
    else:raise ValueError('Unknown trusted scenario codec')
    return {'prediction':state['classes'][index],'probabilities':dict(zip(state['classes'],map(float,probability)))}
