from .features.analytics.estimators import forest_options,boosting_options,svr_options,record as record_estimator
"""Explicit bounded statistical inference, holdout regression and ordered shift diagnostics."""
import numpy as np
import pandas as pd
from scipy import stats
from fastapi import HTTPException
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge, Lasso, ElasticNet, HuberRegressor, QuantileRegressor
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.cross_decomposition import PLSRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error, mean_pinball_loss
from .analysis import table

REGRESSIONS={'ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'}
CHANGES={'cusum','pettitt'}
METHODS=REGRESSIONS|CHANGES|{'onesample_t','paired_t','wilcoxon','levene','friedman','hotelling','kendall'}

def fail(message): raise HTTPException(422,message)
def metric(label,value): return {'label':label,'value':value}
def usage(result,frame,data): result.update(used_rows=len(data),dropped_rows=len(frame)-len(data))

def run(frame,request,features,result):
    method=request.method
    result['notes']=['독립성·대표성·측정 척도 등 적용 가정을 확인하세요. p-value는 귀무가설의 참일 확률이나 효과의 크기가 아닙니다.']
    data=frame[features].replace([np.inf,-np.inf],np.nan).dropna()
    if method=='onesample_t': data=frame[[features[0]]].replace([np.inf,-np.inf],np.nan).dropna()
    usage(result,frame,data)
    if len(data)<(2 if method in {'onesample_t','paired_t'} else len(features)+1 if method=='hotelling' else 3): fail('유효한 관측값이 3개 이상 필요합니다.')
    if method in REGRESSIONS: return regression(frame,request,features,result)
    if method in CHANGES: return change(frame,request,features,result)
    if method in {'onesample_t','paired_t'}:
        from .features.analytics import mean_inference as mean
        from .features.analytics.mean_result import attach
        if method=='onesample_t':
            receipt=mean.one_sample(mean.summarize(data.iloc[:,0].to_numpy()),request.null_mean,request.confidence_level)
            receipt['feature']=features[0]
        else:
            if len(features)!=2:fail('Paired t requires exactly two matched measurements.')
            receipt=mean.paired(data.iloc[:,0].to_numpy(),data.iloc[:,1].to_numpy(),request.confidence_level)
            receipt.update(first_feature=features[0],second_feature=features[1])
        attach(result,receipt)
    elif method=='wilcoxon':
        if len(features)!=2:fail('Paired tests require two matched measurements.')
        a,b=data.iloc[:,0].to_numpy(),data.iloc[:,1].to_numpy()
        if not np.any(a!=b):fail('Wilcoxon requires at least one nonzero paired difference.')
        h=request.hyperparameters
        parameters={'alternative':h.wilcoxon_alternative,'zero_method':h.wilcoxon_zero_method,
                    'correction':h.wilcoxon_correction,'method':'approx'}
        test=stats.wilcoxon(a,b,**parameters)
        result['metrics']=[metric('검정 통계량',test.statistic),metric('p-value',test.pvalue)]
        result['applied_parameters']={'estimator':'Wilcoxon signed-rank','parameters':parameters}
        result['notes'].append(f'Paired differences use {features[0]} minus {features[1]}. The p-value uses a normal approximation.')
    elif method=='levene':
        if request.group not in frame or request.group in features: fail('범주형 집단 열이 필요합니다.')
        groups=[g[features[0]].replace([np.inf,-np.inf],np.nan).dropna().to_numpy() for _,g in frame.loc[frame[request.group].notna()].groupby(request.group,sort=False)]
        if not 2<=len(groups)<=20 or any(len(g)<3 for g in groups): fail('2~20집단, 각 집단 유효 관측 3개 이상이 필요합니다.')
        if all(np.ptp(g)==0 for g in groups): fail('집단 내 변동이 없습니다.')
        center=request.hyperparameters.levene_center
        test=stats.levene(*groups,center=center)
        title='Brown–Forsythe' if center=='median' else 'Levene'
        result['metrics']=[metric(f'{title} W',test.statistic),metric('p-value',test.pvalue)]
        result['applied_parameters']={'estimator':title,'parameters':{'center':center}}
        result.update(used_rows=sum(map(len,groups)),dropped_rows=len(frame)-sum(map(len,groups)))
        result['notes'].append(f'{title} tests equality of group variances using absolute deviations from each group {center}.')
    elif method=='friedman':
        if len(features)<3 or len(data)<10: fail('Friedman에는 대응 조건 3개 이상, 완전한 블록 10개 이상이 필요합니다.')
        if (data.nunique(axis=1)==1).all(): fail('조건 간 순위 차이가 없습니다.')
        test=stats.friedmanchisquare(*(data[c] for c in features));result['metrics']=[metric('Friedman χ²',test.statistic),metric('p-value',test.pvalue)]
        result['notes'].append('각 행은 동일 대상, 각 열은 반복 조건입니다. 작은 표본·조건 수에서 카이제곱 근사의 정확도가 제한됩니다. 사후 집단 비교는 포함하지 않습니다.')
    elif method=='hotelling':
        from .features.analytics.hotelling import evaluate
        receipt=evaluate(data.to_numpy(),features,request.null_mean_by_feature,request.null_mean)
        result['hotelling']=receipt
        result['metrics']=[metric('Hotelling T²',receipt.get('statistic')),metric('F',receipt.get('f_statistic')),metric('p-value',receipt.get('p_value'))]
        result['tables']=[{'title':'Hotelling named reference','columns':list(receipt['features'][0]) if receipt['features'] else [],'rows':receipt['features']}]
    elif method=='kendall':
        if len(features)!=2: fail('Kendall tau-b에는 두 변수만 선택하세요.')
        if any(data[column].nunique()<2 for column in features):fail('Kendall tau-b requires variation in both paired columns.')
        test=stats.kendalltau(data.iloc[:,0],data.iloc[:,1]);result['metrics']=[metric('Kendall tau-b',test.statistic),metric('p-value',test.pvalue)]
        result['notes'].append('동률을 고려한 순위 상관입니다. 완전한 두 변수 쌍으로 계산하며 인과관계를 뜻하지 않습니다.')
    result.setdefault('tables',[]).append(table('사용 변수 요약',data.describe().T.reset_index(names='feature')))
    return result


def regression(frame,request,features,result):
    if request.target not in frame or not pd.api.types.is_numeric_dtype(frame[request.target]) or request.target in features: fail('설명 변수와 다른 수치형 목표 변수를 선택하세요.')
    data=frame[features+[request.target]].replace([np.inf,-np.inf],np.nan).dropna();usage(result,frame,data)
    if len(data)<20 or data[request.target].nunique()<2: fail('회귀 비교는 유효 관측 20개 이상과 목표 변수의 변동이 필요합니다.')
    if request.method in {'svr','quantile_regression'} and len(data)>10000: fail('SVR·분위수 회귀는 10,000행 이하 표본을 명시적으로 선택하세요.')
    from .features.analytics.evaluation import enforce, record
    enforce(request)
    xtrain,xtest,ytrain,ytest=train_test_split(data[features],data[request.target],test_size=request.hyperparameters.test_size,random_state=request.hyperparameters.seed)
    if ytest.nunique()<2: fail('홀드아웃 목표 값에 변동이 없어 평가할 수 없습니다.')
    h=request.hyperparameters
    record(result, request, kind='holdout', split='random_holdout', train_rows=len(xtrain),
           test_rows=len(xtest), seed=h.seed, requested_test_fraction=h.test_size)
    models={
        'ridge':lambda:Ridge(alpha=request.alpha), 'lasso':lambda:Lasso(alpha=request.alpha,max_iter=h.max_iter),
        'elasticnet':lambda:ElasticNet(alpha=request.alpha,l1_ratio=h.l1_ratio,max_iter=h.max_iter),
        'huber':lambda:HuberRegressor(alpha=request.alpha,epsilon=h.epsilon,max_iter=h.max_iter),
        'quantile_regression':lambda:QuantileRegressor(quantile=request.quantile,alpha=request.alpha,solver='highs'),
        'random_forest_regression':lambda:RandomForestRegressor(**forest_options(h)),
        'gradient_boosting_regression':lambda:HistGradientBoostingRegressor(**boosting_options(h)),
        'svr':lambda:SVR(**svr_options(request)),
        'pls_regression':lambda:PLSRegression(n_components=min(h.components or 2,len(features)),scale=False),
    }
    model=make_pipeline(StandardScaler(),models[request.method]())
    import warnings
    from sklearn.exceptions import ConvergenceWarning
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always',ConvergenceWarning)
            from .features.analytics.supervised import fit
            model=fit(models[request.method](),xtrain,ytrain,request,result)
        if any(issubclass(w.category,ConvergenceWarning) for w in caught): result['notes'].append('최적화 수렴 경고: 규제 강도·변수 척도·표본을 조정하고 결과를 재검토하세요.')
        prediction=np.asarray(model.predict(xtest)).reshape(-1)
    except (ValueError,np.linalg.LinAlgError): fail('선택한 변수·매개변수로 회귀를 학습할 수 없습니다.')
    if not np.isfinite(prediction).all(): fail('회귀 예측에 유한하지 않은 값이 발생했습니다.')
    from .features.analytics.residual_diagnostics import evaluate as residual_evaluate
    from .features.analytics.evaluation import public_evaluation
    result['diagnostics']=residual_evaluate(ytest,prediction,evaluation=public_evaluation(result.get('evaluation')))
    result['metrics']=[metric('홀드아웃 R²',r2_score(ytest,prediction)),metric('RMSE',np.sqrt(mean_squared_error(ytest,prediction))),metric('MAE',mean_absolute_error(ytest,prediction))]
    if request.method=='quantile_regression':result['metrics'].append(metric('Pinball loss',mean_pinball_loss(ytest,prediction,alpha=request.quantile)))
    indexes=np.linspace(0,len(prediction)-1,min(5000,len(prediction)),dtype=int)
    result['plot']={'kind':'scatter','x_label':'실제 목표 값','y_label':'예측 값','data':[{'x':float(ytest.iloc[i]),'y':float(prediction[i]),'size':1,'group':'홀드아웃'} for i in indexes]}
    record_estimator(result,model)
    estimator=model.steps[-1][1]
    if hasattr(estimator,'coef_') and np.asarray(estimator.coef_).size==len(features):
        result['tables'] += [table('표준화 변수 공간의 계수',pd.DataFrame({'feature':features,'coefficient':np.asarray(estimator.coef_).reshape(-1)}))]
    elif hasattr(estimator,'feature_importances_'):
        result['tables'] += [table('불순도 기반 중요도 (편향 가능)',pd.DataFrame({'feature':features,'importance':estimator.feature_importances_}))]
    from .features.analytics.simulation import encode
    result['simulation']=encode(model,xtrain,features,request.target)
    result['notes'].append(f'seed={h.seed}, holdout={h.test_size:.0%}. 학습 데이터 내 탐색과 별도 홀드아웃 평가. 표준화는 학습 데이터에만 적합합니다. 시계열·그룹 종속 데이터에는 이 분할을 사용하지 마세요. 계수 유의성·예측구간은 포함하지 않습니다. 분석 실행에 평가 모델의 시뮬레이션 상태를 저장합니다.')
    return result


def change(frame,request,features,result):
    if request.execution_mode=='sample': fail('변화 탐지에는 전체 분석을 사용하세요.')
    orders=request.order_keys
    if len(features)!=1 or not orders or len(set(orders))!=len(orders) or any(c not in frame or c in features for c in orders):fail('Select one measure and distinct order columns.')
    sequence=frame[orders+[features[0]]].copy()
    if sequence[orders].isna().any().any() or sequence.duplicated(orders).any():fail('Combined order values must be unique and complete.')
    if not (pd.api.types.is_numeric_dtype(sequence[orders[0]]) or pd.api.types.is_datetime64_any_dtype(sequence[orders[0]])):fail('The first order column must be numeric or temporal.')
    for c in orders:
        if pd.api.types.is_numeric_dtype(sequence[c]) and not np.isfinite(sequence[c]).all():fail('Order values must be finite.')
    sequence=sequence.sort_values(orders,kind='stable').replace([np.inf,-np.inf],np.nan).dropna();usage(result,frame,sequence)
    x=sequence[features[0]].to_numpy(dtype=float);n=len(x)
    if n<10 or np.std(x)==0: fail('변화 탐지는 변동이 있는 유효 관측 10개 이상이 필요합니다.')
    if request.method=='pettitt':
        score=2*np.cumsum(stats.rankdata(x)) - np.arange(1,n+1)*(n+1)
    else:score=np.cumsum((x-x.mean())/x.std(ddof=1))
    split=int(np.argmax(np.abs(score[:-1])))+1
    result['metrics']=[metric('최대 변화 점수',float(np.abs(score[split-1]))),metric('분할 이전 유효 행 수',split),metric('이전 평균',x[:split].mean()),metric('이후 평균',x[split:].mean())]
    if request.method=='pettitt':
        result['metrics'].append(metric('근사 p-value',min(1.,2*np.exp(-6*score[split-1]**2/(n**3+n**2)))))
    result['tables']=[table('변화 후보 경계',pd.DataFrame([{'last_before':str(tuple(sequence[c].iloc[split-1] for c in orders)) if len(orders)>1 else str(sequence.iloc[split-1,0]),'first_after':str(tuple(sequence[c].iloc[split] for c in orders)) if len(orders)>1 else str(sequence.iloc[split,0])}]))]
    indexes=np.linspace(0,n-1,min(5000,n),dtype=int)
    result['plot']={'kind':'line','x_axis_type':'value','x_label':'정렬 후 유효 관측 순번','y_label':'변화 점수','data':[{'x':int(i+1),'label':str(i+1),'value':float(score[i])} for i in indexes]}
    result['notes'].append('순서 열 오름차순, 결측 측정 제외 후 단일 변화 후보를 찾습니다. 불규칙 시간 간격을 동일 간격으로 재표본화하지 않습니다. 그림은 최대 5,000점입니다. 후보는 확정된 변화가 아니며 다중 변화점·온라인 경보를 제공하지 않습니다.')
    result['notes'].append('Pettitt는 평균 순위와 단일 위치 변화의 근사 p-value를 사용하며 동률·자기상관에서 보정되지 않습니다.' if request.method=='pettitt' else '회고적 중심화 CUSUM입니다. 평균 이동 후보 점수를 제공하며 임계값·p-value·온라인 감시 규칙은 제공하지 않습니다.')
    return result
