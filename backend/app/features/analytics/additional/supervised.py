"""Independent holdout evaluation plus bounded data-only prediction sensitivity."""
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures,SplineTransformer
from sklearn.linear_model import LinearRegression,BayesianRidge
from sklearn.tree import DecisionTreeClassifier,DecisionTreeRegressor
from sklearn.neighbors import KNeighborsClassifier,KNeighborsRegressor
from sklearn.naive_bayes import GaussianNB
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score,balanced_accuracy_score,f1_score,log_loss,confusion_matrix,roc_auc_score,r2_score,mean_squared_error,mean_absolute_error
from ..stable_coordinates import StableStandardScaler
from ..classifier_orientation import normalize_labels,orientation
from ..evaluation import enforce,record,public_evaluation
from ..estimators import record as record_estimator
from ..simulation import encode
from .catalog import METHODS


def estimator(method,p):
    if method.startswith(('xgboost_','lightgbm_','catboost_')):
        from .boosting import make
        return make(method,p)
    if method in {'decision_tree_classification','decision_tree_regression'}:
        trees={key:p[key] for key in ('max_depth','min_samples_leaf','min_samples_split','splitter')}
        trees['random_state']=p['seed']
        if method=='decision_tree_classification':return DecisionTreeClassifier(**trees,criterion=p['criterion'])
        return DecisionTreeRegressor(**trees)
    if method=='svm_classification':return SVC(C=p['C'],kernel=p['kernel'],gamma=p['gamma'],degree=p['degree'],probability=True,random_state=p['seed'],cache_size=64)
    if method in {'knn_classification','knn_regression'}:
        cls=KNeighborsClassifier if method=='knn_classification' else KNeighborsRegressor
        return cls(n_neighbors=p['neighbors'],weights=p['weights'],metric=p['metric'],algorithm='brute',n_jobs=1)
    if method=='gaussian_naive_bayes':return GaussianNB(var_smoothing=p['var_smoothing'])
    if method=='bayesian_ridge':return BayesianRidge(alpha_1=p['alpha_1'],lambda_1=p['lambda_1'],max_iter=p['max_iter'])
    if method=='gam':
        from sklearn.linear_model import Ridge
        return Pipeline([('spline',SplineTransformer(n_knots=p['knots'],degree=p['degree'],include_bias=False,extrapolation='constant')),('regression',Ridge(alpha=p['alpha']))])
    if method=='polynomial_regression':return Pipeline([('polynomial',PolynomialFeatures(degree=p['degree'],interaction_only=p['interaction_only'],include_bias=False)),('regression',LinearRegression(n_jobs=1))])
    raise ValueError('Unknown trusted supervised estimator')


def run(frame,request,p,result):
    enforce(request);classification=METHODS[request.method]['family']=='classification'
    x=frame[request.features];y=normalize_labels(frame[request.target]) if classification else frame[request.target].astype(float)
    xt,xv,yt,yv=train_test_split(x,y,test_size=p['test_size'],random_state=p['seed'],stratify=y if classification else None)
    record(result,request,kind='holdout',split='stratified_random_holdout' if classification else 'random_holdout',train_rows=len(xt),test_rows=len(xv),seed=p['seed'],requested_test_fraction=p['test_size'])
    model=Pipeline([('scale',StableStandardScaler()),('model',estimator(request.method,p))])
    import warnings
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always');model.fit(xt,yt)
    result['notes']+=list(dict.fromkeys(str(warning.message)[:400] for warning in caught))[:5]
    record_estimator(result,model)
    prediction=np.asarray(model.predict(xv)).reshape(-1)
    if classification:
        classes=model.classes_.tolist();probability=model.predict_proba(xv);selected=orientation(classes,request.classification_positive_class)
        result['classification']=selected
        result['metrics']=[{'label':key,'value':float(value)} for key,value in {'Accuracy':accuracy_score(yv,prediction),'Balanced accuracy':balanced_accuracy_score(yv,prediction),'Macro F1':f1_score(yv,prediction,average='macro',zero_division=0),'Log loss':log_loss(yv,probability,labels=classes)}.items()]
        if len(classes)==2:result['metrics'].append({'label':'ROC AUC (positive='+selected['positive_class']+')','value':float(roc_auc_score(yv.eq(selected['positive_class']),probability[:,selected['probability_column']]))})
        matrix=confusion_matrix(yv,prediction,labels=classes);name='actual'
        while name in classes:name='_'+name
        result['tables'].append({'title':'Confusion matrix (actual rows, predicted columns)','columns':[name,*classes],'rows':[{name:label,**dict(zip(classes,map(int,matrix[i])))} for i,label in enumerate(classes)]})
        result['plot']={'kind':'heatmap','value_min':0,'value_max':int(matrix.max()),'value_format':'count','x_label':'Predicted class','y_label':'Actual class','labels':classes,'data':[[j,i,int(matrix[i,j])] for i in range(len(classes)) for j in range(len(classes))]}
        from ..classifier_diagnostics import build
        result['diagnostics']=build(yv.to_numpy(),probability,classes,result['evaluation'],positive_class=request.classification_positive_class)
    else:
        prediction=np.asarray(prediction).reshape(-1)
        if not np.isfinite(prediction).all():raise ValueError('Nonfinite regression predictions')
        result['metrics']=[{'label':key,'value':float(value)} for key,value in {'Holdout R²':r2_score(yv,prediction),'RMSE':np.sqrt(mean_squared_error(yv,prediction)),'MAE':mean_absolute_error(yv,prediction)}.items()]
        keep=np.linspace(0,len(xv)-1,min(5000,len(xv)),dtype=int)
        result['plot']={'kind':'scatter','x_label':'Observed target','y_label':'Holdout prediction','data':[{'x':float(yv.iloc[i]),'y':float(prediction[i]),'size':1,'group':'Holdout'} for i in keep]}
        from ..residual_diagnostics import evaluate
        result['diagnostics']=evaluate(yv,prediction,evaluation=public_evaluation(result['evaluation']))
        if request.method=='bayesian_ridge':
            _,std=model.named_steps['model'].predict(model.named_steps['scale'].transform(xv),return_std=True)
            result['tables'].append({'title':'Bayesian predictive uncertainty (holdout)','columns':['observed','prediction','posterior_predictive_std'],'rows':[{'observed':float(yv.iloc[i]),'prediction':float(prediction[i]),'posterior_predictive_std':float(std[i])} for i in keep[:1000]]})
            result['notes'].append('Bayesian ridge evidence optimization and posterior predictive standard deviation are conditional on its Gaussian linear/prior assumptions.')
    from fastapi import HTTPException
    try:result['simulation']=encode(model,xt,request.features,request.target,classification=classification)
    except HTTPException as error:
        if error.status_code!=422:raise
        result['notes'].append('Predictive analysis succeeded, but scenario state is unavailable: '+str(error.detail))
    result['notes'].append('Preprocessing is fitted on training observations only. Holdout values never fit preprocessing or the estimator. Predictions and sensitivity are not causal effects.')
    if request.method=='svm_classification':result['notes'].append('SVC probability estimates use libsvm internal training-fold calibration; decision-vote labels may differ from the maximum-probability class.')
    return result
