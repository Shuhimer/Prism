from .estimators import forest_options,boosting_options,record as record_estimator
"""Training-only parameter selection and held-out classification evaluation."""
import warnings
from sklearn.exceptions import ConvergenceWarning
import numpy as np
import pandas as pd
from fastapi import HTTPException
from sklearn.pipeline import Pipeline
from .stable_coordinates import StableStandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split, RandomizedSearchCV, StratifiedKFold, KFold, TimeSeriesSplit
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, log_loss, confusion_matrix, roc_auc_score, make_scorer, mean_pinball_loss

CLASSIFIERS={'logistic_classification','random_forest_classification','gradient_boosting_classification'}


def fit(model, x, y, request, result, classification=False, temporal=False):
    pipeline=Pipeline([('scale',StableStandardScaler()),('model',model)])
    note='Predictors use stable anchor/range preconditioning followed by standardization, fitted inside each training fold; held-out observations never determine preprocessing moments.'
    if note not in result['notes']:result['notes'].append(note)
    def final_fit(estimator):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always',ConvergenceWarning)
            estimator.fit(x,y)
        if any(issubclass(item.category,ConvergenceWarning) for item in caught):
            note='Final model optimization did not converge. Review regularization, feature scales and iteration limits before using predictions.'
            if note not in result['notes']:result['notes'].append(note)
        return estimator
    if not request.tuning.enabled:
        return final_fit(pipeline)
    if len(x)>20000:
        raise HTTPException(422,'Automatic search is limited to 20,000 training rows. Select an explicit sample first.')
    folds=request.tuning.folds
    if classification and pd.Series(y).value_counts().min()<folds:
        raise HTTPException(422,'Each training class needs at least one observation per CV fold.')
    params=model.get_params()
    grid={}
    if 'alpha' in params:grid['model__alpha']=[request.alpha*.1,request.alpha,request.alpha*10]
    if 'C' in params:grid['model__C']=[request.alpha*.1,request.alpha,request.alpha*10]
    if 'max_depth' in params:grid['model__max_depth']=sorted({max(1,request.hyperparameters.max_depth//2),request.hyperparameters.max_depth})
    if 'learning_rate' in params:grid['model__learning_rate']=sorted({max(.001,request.hyperparameters.learning_rate/3),request.hyperparameters.learning_rate,min(1.,request.hyperparameters.learning_rate*3)})
    if 'n_components' in params:grid['model__n_components']=list(range(1,min(x.shape[1],request.hyperparameters.components or 2)+1))
    if not grid:raise HTTPException(422,'No supported search space for this method.')
    cv=TimeSeriesSplit(folds) if temporal else (StratifiedKFold(folds,shuffle=True,random_state=request.hyperparameters.seed) if classification else KFold(folds,shuffle=True,random_state=request.hyperparameters.seed))
    quantile = request.method == 'quantile_regression'
    scoring = 'balanced_accuracy' if classification else 'neg_mean_pinball_loss' if quantile else 'neg_root_mean_squared_error'
    scorer = make_scorer(mean_pinball_loss, alpha=request.quantile, greater_is_better=False) if quantile else scoring
    search=RandomizedSearchCV(pipeline,grid,n_iter=min(request.tuning.trials,int(np.prod([len(v) for v in grid.values()]))),cv=cv,scoring=scorer,random_state=request.hyperparameters.seed,n_jobs=1,error_score='raise',return_train_score=False,refit=False)
    with warnings.catch_warnings(record=True) as search_warnings:
        warnings.simplefilter('always',ConvergenceWarning)
        search.fit(x,y)
    if any(issubclass(item.category,ConvergenceWarning) for item in search_warnings):
        result['notes'].append('Some parameter-search folds did not converge; this does not establish nonconvergence of the final fitted model.')
    result['tables'].append({'title':'Training-only parameter search','columns':['parameters','cv_score','rank'],'rows':[{'parameters':str(p),'cv_score':float(score),'rank':int(rank)} for p,score,rank in zip(search.cv_results_['params'],search.cv_results_['mean_test_score'],search.cv_results_['rank_test_score'])]})
    result['search']={'best_parameters':search.best_params_,'cv_score':float(search.best_score_),'folds':folds,'trials':len(search.cv_results_['params']),'scoring':scoring}
    result['notes'].append('Parameter search uses training folds only; final holdout is untouched. The reported CV selection score is maximized; quantile regression uses negative pinball loss and other regressions use negative RMSE. Search space is bounded, not an exhaustive optimum.')
    return final_fit(pipeline.set_params(**search.best_params_))


def run(frame, request, features, result):
    from .evaluation import enforce, record
    enforce(request)
    from .simulation import encode
    if request.target not in frame or request.target in features:raise HTTPException(422,'Select a target distinct from predictors.')
    data=frame[features+[request.target]].replace([np.inf,-np.inf],np.nan).dropna()
    from .classifier_orientation import normalize_labels,orientation
    y=normalize_labels(data[request.target]);x=data[features]
    if len(data)<30 or not 2<=y.nunique()<=20 or y.value_counts().min()<4:raise HTTPException(422,'Classification requires 30 complete rows, 2–20 classes, and at least 4 rows per class.')
    orientation(sorted(y.unique().tolist()),request.classification_positive_class)
    h=request.hyperparameters
    try:xt,xv,yt,yv=train_test_split(x,y,test_size=h.test_size,stratify=y,random_state=h.seed)
    except ValueError as exc:raise HTTPException(422,'Insufficient observations per class for the selected holdout.') from exc
    weight=None if h.class_weight=='none' else 'balanced'
    model={
        'logistic_classification':lambda:LogisticRegression(C=request.alpha,max_iter=h.max_iter,class_weight=weight,random_state=h.seed,solver=h.logistic_solver,tol=h.logistic_tol),
        'random_forest_classification':lambda:RandomForestClassifier(**forest_options(h,True),class_weight=weight),
        'gradient_boosting_classification':lambda:HistGradientBoostingClassifier(**boosting_options(h),class_weight=weight),
    }[request.method]()
    record(result, request, kind='holdout', split='stratified_random_holdout',
           train_rows=len(xt), test_rows=len(xv), seed=h.seed, requested_test_fraction=h.test_size)
    fitted=fit(model,xt,yt,request,result,classification=True)
    record_estimator(result,fitted)
    pred=fitted.predict(xv);proba=fitted.predict_proba(xv);classes=fitted.classes_.tolist()
    result.update(used_rows=len(data),dropped_rows=len(frame)-len(data))
    result['metrics']=[{'label':k,'value':float(v)} for k,v in {'Accuracy':accuracy_score(yv,pred),'Balanced accuracy':balanced_accuracy_score(yv,pred),'Macro F1':f1_score(yv,pred,average='macro',zero_division=0),'Log loss':log_loss(yv,proba,labels=classes)}.items()]
    selected=orientation(classes,request.classification_positive_class)
    result['classification']=selected
    if len(classes)==2:
        index=selected['probability_column']
        result['metrics'].append({'label':f'ROC AUC (positive={classes[index]})','value':float(roc_auc_score(yv.eq(classes[index]),proba[:,index]))})
    matrix=confusion_matrix(yv,pred,labels=classes)
    actual_column='actual'
    while actual_column in classes:actual_column='_'+actual_column
    result['tables'].append({'title':'Confusion matrix (actual rows, predicted columns)','columns':[actual_column,*classes],
        'rows':[{actual_column:c,**dict(zip(classes,map(int,matrix[i])))} for i,c in enumerate(classes)]})
    result['plot']={'kind':'heatmap','value_min':0,'value_max':int(matrix.max()),'value_format':'count','x_label':'Predicted class','y_label':'Actual class','labels':classes,'data':[[j,i,int(matrix[i,j])] for i in range(len(classes)) for j in range(len(classes))]}
    from .classifier_diagnostics import build as probability_diagnostics
    result['diagnostics'] = probability_diagnostics(yv.to_numpy(), proba, classes, result.get('evaluation'),
        positive_class=request.classification_positive_class)
    result['simulation']=encode(fitted,xt,features,request.target,classification=True)
    result['notes'].append(f'Stratified holdout {h.test_size:.0%}; seed={h.seed}. Numeric predictors, no automatic categorical encoding. Probabilities are model estimates, not causal effects or calibrated guarantees.')
    return result
