"""Statistical and mining methods with explicit missing-value handling."""
import json
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from scipy import stats
from sklearn.cluster import DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from .ingestion import records


from .features.analytics.schema import Hyperparameters, Tuning
from .features.analytics.simulation import ScenarioRequest


from .features.analytics.change_points import ChangePointSettings

class AnalysisConfig(BaseModel):
    change_points: ChangePointSettings = Field(default_factory=ChangePointSettings)
    scenario_run_id: str = Field(default='', max_length=100)
    scenario: ScenarioRequest | None = None
    hyperparameters: Hyperparameters = Field(default_factory=Hyperparameters)
    tuning: Tuning = Field(default_factory=Tuning)
    event_column: str = ''
    observation_unit: Literal['unknown','independent','time','grouped'] = 'unknown'
    alpha: float = Field(default=1.0, gt=0, le=100000, allow_inf_nan=False)
    quantile: float = Field(default=.5, gt=0, lt=1, allow_inf_nan=False)
    confidence_level: float = Field(default=.95,ge=.5,le=.999,allow_inf_nan=False)
    positive_category: str = Field(default='',max_length=8192)
    null_mean: float = Field(default=0, allow_inf_nan=False)
    null_mean_by_feature: dict[str, float] | None = None
    order_column: str = ''
    order_columns: list[str] = Field(default_factory=list, max_length=16)

    @property
    def order_keys(self):
        return self.order_columns or ([self.order_column] if self.order_column else [])

    persist_model: bool = False
    method: Literal['hdbscan', 'bootstrap_mean_ci', 'agglomerative_clustering', 'seasonal_decompose', 'welch_anova', 'ks_2samp', 'gaussian_mixture', 'fisher_exact', 'mcnemar', 'chi_square', 'logistic_classification', 'random_forest_classification', 'gradient_boosting_classification', 'autoregression', 'association_rules', 'kaplan_meier', 'cox_ph', 'regression_compare', 'descriptive', 'correlation', 'ttest', 'anova', 'regression', 'kmeans', 'dbscan', 'pca', 'isolation_forest', 'ecdf', 'qq', 'normality', 'mannwhitney', 'kruskal', 'lof', 'onesample_t', 'paired_t', 'wilcoxon', 'levene', 'friedman', 'hotelling', 'kendall', 'ridge', 'lasso', 'elasticnet', 'huber', 'quantile_regression', 'random_forest_regression', 'gradient_boosting_regression', 'svr', 'pls_regression', 'cusum', 'pettitt', 'ruptures']
    features: list[str] = Field(default_factory=list)
    target: str = ''
    group: str = ''
    k: int = Field(default=3, ge=2, le=12)
    eps: float = Field(default=.7, gt=0, le=20)
    min_samples: int = Field(default=5, ge=2, le=100)
    contamination: float = Field(default=.05, gt=0, le=.5)
    correlation: Literal['pearson', 'spearman'] = 'pearson'
    execution_mode: Literal['auto', 'exact', 'sample', 'latest'] = 'auto'
    sample_size: int = Field(default=50000, ge=5, le=100000)

    @model_validator(mode='after')
    def bounded_features(self):
        if self.method!='descriptive' and len(self.features)>30:
            raise ValueError('At most 30 features are supported for this analysis method.')
        return self


def table(title: str, frame: pd.DataFrame):
    frame.columns = frame.columns.astype(str)
    return {'title': title, 'columns': frame.columns.tolist(), 'rows': records(frame.head(1000))}


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def run(frame: pd.DataFrame, request: AnalysisConfig):
    from .features.analytics.evaluation import enforce, annotate
    enforce(request)
    return annotate(_run(frame, request), request)


def _run(frame: pd.DataFrame, request: AnalysisConfig):
    if request.method=='hdbscan':
        from .features.analytics.density_hierarchy_policy import validate
        validate(request,list(dict.fromkeys(request.features or frame.select_dtypes(include='number').columns.tolist()[:8])))
    if request.method=='bootstrap_mean_ci':
        from .features.analytics.bootstrap_policy import validate
        validate(request,list(dict.fromkeys(request.features or frame.select_dtypes(include='number').columns.tolist()[:8])))
    if request.method=='agglomerative_clustering':
        from .features.analytics.agglomerative_policy import validate
        validate(request,list(dict.fromkeys(request.features or frame.select_dtypes(include='number').columns.tolist()[:8])))
    if request.method=='ks_2samp':
        from .features.analytics.ks_two_sample_scope import validate_settings
        validate_settings(request)
    if request.method=='gaussian_mixture':
        from .features.analytics.gaussian_mixture_policy import validate
        validate(request,list(dict.fromkeys(request.features or frame.select_dtypes(include='number').columns.tolist()[:8])))
    from .features.analytics.aggregate_handlers import get_handler
    from .features.analytics.ordered_handlers import get_handler as ordered_handler
    handler=get_handler(request.method) or ordered_handler(request.method)
    if handler is not None:
        return clean(handler.run_frame(frame,request))
    numeric = frame.select_dtypes(include='number').columns.tolist()
    features = list(dict.fromkeys([request.target] if request.method=='kaplan_meier' else request.features or numeric[:8]))
    from .features.analytics.feature_policy import INDEPENDENT,feature_policy
    from .features.analytics.column_batches import run_columns
    if request.method in INDEPENDENT and len(features)>1:
        return run_columns(request.model_copy(update={'features':features}),lambda spec:run(frame,spec))
    from .features.analytics.numeric_summary_handlers import get_handler as numeric_summary_handler
    summary=numeric_summary_handler(request.method)
    if summary is not None:
        return clean(summary.run_frame(frame,request.model_copy(update={'features':features})))
    if request.execution_mode in {'auto','latest','sample'}:
        from .features.analytics.adaptive import prepare_frame, annotate as annotate_selection
        effective=request.model_copy(update={'execution_mode':'exact','features':features})
        if request.method=='ruptures':
            from .features.analytics.adaptive import guard
            guard(request,len(frame))
            value=run(frame,effective);value['parameters']['execution_mode']=request.execution_mode;return value
        selected,selection=prepare_frame(frame,request.model_copy(update={'features':features}))
        return annotate_selection(run(selected,effective),selection,request,selected)
    if not features or any(col not in (frame.columns if request.method=='descriptive' else numeric) for col in features):
        raise HTTPException(422, '분석할 수치형 열을 선택해 주세요.')
    policy=feature_policy(request.method)
    if policy['mode'] in {'paired','ordered'} and len(features)!=policy['maximum']:
        raise HTTPException(422,policy['description'])
    from .features.analytics.estimators import validate as validate_estimator
    validate_estimator(request,features)
    data = frame[features].replace([np.inf, -np.inf], np.nan)
    complete = data.dropna()
    result = {'parameters': {**request.model_dump(), 'features': features}, 'method': request.method, 'source_rows': len(frame), 'used_rows': len(complete),
              'dropped_rows': len(frame) - len(complete), 'tables': [], 'metrics': [], 'plot': None,
              'notes': ['결측값·무한대가 있는 행은 모델 분석에서 제외합니다. 탐색적 분석 결과이며 인과관계를 의미하지 않습니다.']}
    from .features.analytics.service import METHODS as new_methods, run as new_run
    if request.method in new_methods:
        return clean(new_run(frame, request, features, result))
    if request.tuning.enabled and request.method not in {'ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'}:
        raise HTTPException(422, 'Automatic search is available for supervised prediction methods only.')
    if request.method == 'regression_compare':
        from .regression_compare import run as compare
        return clean(compare(frame, request, features, result))
    from .advanced_analysis import METHODS, run as run_advanced
    if request.method in METHODS:
        return clean(run_advanced(frame, request, features, result))
    if request.method in {'ecdf', 'qq', 'normality', 'mannwhitney', 'kruskal', 'lof'}:
        from .exploratory import run as run_exploratory
        return clean(run_exploratory(frame, request, features, result))
    if request.method == 'descriptive':
        description = data.describe(include='all').T.reset_index(names='column')
        description['dtype']=[str(data[name].dtype) for name in features]
        description['unique']=data.nunique(dropna=True).values
        description['missing'] = data.isna().sum().values
        description['skewness'] = [data[name].skew() if pd.api.types.is_numeric_dtype(data[name]) else None for name in features]
        for index,name in enumerate(features):
            if not pd.api.types.is_numeric_dtype(data[name]):
                for key in ['mean','std','25%','50%','75%','skewness']:
                    if key in description:description.loc[index,key]=None
                valid=data[name].dropna().astype(str)
                description.loc[index,'min']=valid.min() if len(valid) else None
                description.loc[index,'max']=valid.max() if len(valid) else None

        result['tables'] = [{'title':'기술 통계','columns':description.columns.tolist(),'rows':records(description)}]
        result['notes'] = ['각 열의 유효한 수치를 개별 사용합니다. 표준편차는 표본 표준편차(ddof=1)입니다.']
        result['used_rows'] = len(frame)
        result['dropped_rows'] = 0
    elif request.method == 'correlation':
        if len(features) < 2:
            raise HTTPException(422, '상관 분석은 2개 이상의 수치형 열이 필요합니다.')
        corr = data.corr(method=request.correlation, min_periods=3)
        result['tables'] = [table('상관계수', corr.reset_index(names='column'))]
        observed=data.notna().astype('int64')
        result['tables'].append(table('Pairwise observation counts',observed.T.dot(observed).reset_index(names='column')))
        result['plot'] = {'kind': 'heatmap', 'labels': features, 'data': [[i, j, clean(corr.iloc[j, i])] for i in range(len(features)) for j in range(len(features))]}
        result['notes'] = ['각 열 쌍의 유효값을 사용합니다. 표본이 3개 미만이거나 상수인 열 쌍은 상관계수를 계산하지 않습니다.']
        result['used_rows'] = len(frame)
        result['dropped_rows'] = 0
    elif request.method in {'ttest', 'anova'}:
        if request.group not in frame or request.group in features:
            raise HTTPException(422, '집단 구분에 사용할 범주형 열을 선택해 주세요.')
        labels = frame[request.group].dropna().astype(str).unique().tolist()
        if request.method == 'ttest' and len(labels) != 2:
            raise HTTPException(422, 'Welch t 검정에는 정확히 두 집단이 필요합니다.')
        if not 2 <= len(labels) <= 20:
            raise HTTPException(422, '집단은 2~20개여야 합니다.')
        groups = [frame.loc[frame[request.group].notna() & frame[request.group].astype(str).eq(label), features[0]].replace([np.inf, -np.inf], np.nan).dropna().to_numpy() for label in labels]
        if any(len(group) < 2 for group in groups):
            raise HTTPException(422, '각 집단에 유효한 관측값이 2개 이상 필요합니다.')
        if request.method!='ttest' and all(np.var(group) == 0 for group in groups):
            raise HTTPException(422, '집단 내 변동이 없어 검정을 계산할 수 없습니다.')
        test = None if request.method == 'ttest' else stats.f_oneway(*groups)
        result['metrics'] = [] if test is None else [{'label': '검정 통계량', 'value': test.statistic}, {'label': 'p-value', 'value': test.pvalue}]
        result['tables'] = [table('집단별 요약', pd.DataFrame([{'group': label, 'count': len(group), 'mean': np.mean(group), 'std': np.std(group, ddof=1)} for label, group in zip(labels, groups)]))]
        result['used_rows'] = sum(map(len, groups))
        result['dropped_rows'] = len(frame) - result['used_rows']
        if request.method == 'ttest':
            from .features.analytics import mean_inference as mean
            from .features.analytics.mean_result import attach
            receipt=mean.welch(mean.summarize(groups[0]),mean.summarize(groups[1]),request.confidence_level)
            receipt.update(first_group=str(labels[0]),second_group=str(labels[1]),feature=features[0])
            attach(result,receipt)
        result['notes'].append('첫 번째 선택 변수만 검정합니다. 독립 관측·표본 추출 및 분포 가정은 사용자가 검토해야 합니다. ANOVA는 등분산 가정을 사용합니다.')
    elif request.method == 'regression':
        if request.target not in numeric or request.target in features:
            raise HTTPException(422, '설명 변수와 다른 수치형 목표 변수를 선택해 주세요.')
        joined = frame[features + [request.target]].replace([np.inf, -np.inf], np.nan).dropna()
        if len(joined) < max(5, len(features) + 2):
            raise HTTPException(422, '회귀 분석에 사용할 완전한 데이터가 부족합니다.')
        x, y = joined[features], joined[request.target]
        if y.nunique() < 2:
            raise HTTPException(422, '목표 변수에 변동이 있어야 합니다.')
        if len(joined) >= 20:
            train_x, test_x, train_y, test_y = train_test_split(x, y, test_size=request.hyperparameters.test_size, random_state=request.hyperparameters.seed)
            scope = f'홀드아웃 {request.hyperparameters.test_size:.0%} 평가 · seed={request.hyperparameters.seed}'
        else:
            train_x, test_x, train_y, test_y = x, x, y, y
            scope = '학습 데이터 평가 · 표본 20개 미만'
        from .features.analytics.evaluation import record
        record(result, request, kind='holdout' if len(joined)>=20 else 'training',
               split='random_holdout' if len(joined)>=20 else 'resubstitution',
               train_rows=len(train_x), test_rows=len(test_x), seed=request.hyperparameters.seed,
               requested_test_fraction=request.hyperparameters.test_size,
               reason=None if len(joined)>=20 else 'fewer_than_20_complete_rows')
        model = LinearRegression().fit(train_x, train_y)
        from .features.analytics.estimators import record as record_estimator
        record_estimator(result,model)
        prediction = model.predict(test_x)
        from .features.analytics.residual_diagnostics import evaluate as residual_evaluate
        from .features.analytics.evaluation import public_evaluation
        result['diagnostics']=residual_evaluate(test_y,prediction,evaluation=public_evaluation(result.get('evaluation')))
        from .features.analytics.linear_state import encode_linear
        result['simulation'] = encode_linear(model,train_x,features,request.target)
        result['used_rows'] = len(joined)
        result['dropped_rows'] = len(frame) - len(joined)
        result['metrics'] = [{'label': 'R²', 'value': r2_score(test_y, prediction)}, {'label': 'RMSE', 'value': np.sqrt(mean_squared_error(test_y, prediction))}]
        result['tables'] = [table('회귀 계수', pd.DataFrame({'feature': ['절편'] + features, 'coefficient': [model.intercept_] + model.coef_.tolist()}))]
        result['plot'] = {'kind': 'scatter', 'data': [{'x': float(actual), 'y': float(predicted), 'group': '예측', 'size': 1} for actual, predicted in list(zip(test_y, prediction))[:5000]]}
        result['notes'].append(scope + ' · X=실제, Y=예측. 계수의 통계적 유의성 검정은 포함하지 않습니다.')
    else:
        if len(features) < 2 or len(complete) < 5:
            raise HTTPException(422, '마이닝 분석은 2개 이상의 수치형 열과 5개 이상의 완전한 행이 필요합니다.')
        if (complete.nunique() < 2).all():
            raise HTTPException(422, '변수에 변동이 없어 모델을 학습할 수 없습니다.')
        scaled = StandardScaler().fit_transform(complete)
        result['notes'].append('선택 변수에 StandardScaler 표준화 적용 · 시각화는 최대 5,000행')
        if request.method == 'kmeans':
            if request.k >= len(complete) or request.k > len(np.unique(scaled, axis=0)):
                raise HTTPException(422, '군집 수는 유효 행 수보다 작고 고유 관측값 수 이하여야 합니다.')
            from .features.analytics.estimators import kmeans_options
            model = KMeans(**kmeans_options(request)).fit(scaled)
            labels = model.labels_
            metrics = [{'label': '군집 수', 'value': request.k}, {'label': 'Inertia', 'value': model.inertia_}]
            if 1 < len(set(labels)) < len(labels):
                from .features.analytics.clustering_metrics import bounded_silhouette
                score,note=bounded_silhouette(scaled,labels)
                if score is not None:metrics.append({'label':'Silhouette','value':score})
                if note:result['notes'].append(note)
            result['metrics'] = metrics
        elif request.method == 'dbscan':
            # Limit neighbor-search memory for interactive local runs.
            if len(complete) > 10_000:
                raise HTTPException(422, 'DBSCAN은 메모리 사용량을 위해 10,000행 이하 데이터로 실행해 주세요.')
            from .features.analytics.estimators import neighbor_options
            model=DBSCAN(eps=request.eps,min_samples=request.min_samples,**neighbor_options(request.hyperparameters)).fit(scaled)
            labels=model.labels_
            result['metrics'] = [{'label': '군집 수', 'value': len(set(labels) - {-1})}, {'label': '노이즈 행', 'value': int((labels == -1).sum())}]
            result['notes'].append('군집 -1은 노이즈입니다. eps는 표준화 공간의 거리입니다.')
        elif request.method == 'pca':
            model = PCA(n_components=request.hyperparameters.pca_components).fit(scaled)
            projected = model.transform(scaled)
            result['metrics'] = [{'label':f'PC{j+1} 설명 분산','value':v} for j,v in enumerate(model.explained_variance_ratio_)]
            result['tables'] = [table('성분 가중치', pd.DataFrame({'feature':features,**{f'PC{j+1}':v for j,v in enumerate(model.components_)}}))]
            result['plot'] = {'kind': 'scatter', 'data': [{'x': float(row[0]), 'y': float(row[1]), 'group': 'PCA', 'size': 1} for row in projected[:5000]]}
            from .features.analytics.estimators import record as record_estimator
            record_estimator(result,model)
            return clean(result)
        else:
            from .features.analytics.estimators import isolation_options
            model=IsolationForest(**isolation_options(request,len(scaled))).fit(scaled)
            labels=model.predict(scaled)
            result['metrics'] = [{'label': '이상치', 'value': int((labels == -1).sum())}, {'label': '정상', 'value': int((labels == 1).sum())}]
        from .features.analytics.estimators import record as record_estimator
        record_estimator(result,model)
        output = complete.copy()
        row_name = 'source_row'
        while row_name in output:
            row_name = '_' + row_name
        label_name = 'cluster' if request.method != 'isolation_forest' else 'label'
        while label_name in output:
            label_name = '_' + label_name
        output.insert(0, row_name, complete.index.to_numpy() + 1)
        output[label_name] = labels
        result['tables'] = [table('행별 분석 결과 (처음 1,000행)', output)]
        grouped = pd.DataFrame({'group': labels}).value_counts().reset_index(name='count')
        result['tables'].insert(0, table('집단별 행 수', grouped))
        indexes = np.linspace(0, len(complete) - 1, min(5000, len(complete)), dtype=int)
        result['plot'] = {'kind': 'scatter', 'data': [{'x': float(complete.iloc[i, 0]), 'y': float(complete.iloc[i, 1]), 'group': str(labels[i]), 'size': 1} for i in indexes]}
    return clean(result)
