from .features.analytics.estimators import kmeans_options,record as record_estimator,validate as validate_estimator
from .measurements import measured
"""Native aggregate statistics and bounded/streaming model execution."""
import math
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import IncrementalPCA
from sklearn.metrics import silhouette_score
from fastapi import HTTPException
from pydantic import ValidationError
from . import engine as e, storage
from .analysis import AnalysisConfig, clean, run as run_frame
from .query_models import CrossFilter


def table(title, rows, columns=None):
    return {'title':title,'columns':columns or (list(rows[0]) if rows else []),'rows':rows[:1000]}


def result_base(profile, request):
    return {'method':request.method,'parameters':request.model_dump(),'source_rows':profile['rows'],'used_rows':profile['rows'],'dropped_rows':0,'tables':[],'metrics':[],'plot':None,'notes':[],'engine':'duckdb','sampled':False}


@storage.pinned_entry
@measured
@storage.metadata_entry
def run(identifier, request: AnalysisConfig, filters: list[CrossFilter] | None = None):
    import hashlib
    import json
    import importlib.metadata
    try:
        filters = [CrossFilter.model_validate(item.model_dump() if isinstance(item, CrossFilter) else item) for item in (filters or [])]
    except ValidationError as exc:
        raise HTTPException(422, '분석 필터의 열, 연산자와 값을 확인해 주세요.') from exc
    if filters and request.persist_model:
        raise HTTPException(422, '필터가 적용된 분석의 모델 저장은 지원하지 않습니다. persist_model을 해제해 주세요.')
    if request.method in {'ecdf','qq'}:
        from .features.analytics.descriptive_distribution import validate_workflow
        validate_workflow(request)
    if request.method=='hdbscan':
        from .features.analytics.density_hierarchy_policy import validate
        validate(request,request.features or ['__default_numeric_features__'])
    if request.method=='bootstrap_mean_ci':
        from .features.analytics.bootstrap_policy import validate
        validate(request,request.features or ['__default_numeric_features__'])
    if request.method=='agglomerative_clustering':
        from .features.analytics.agglomerative_policy import validate
        validate(request,request.features or ['__default_numeric_features__'])
    if request.method=='seasonal_decompose':
        from .features.analytics.regular_series_policy import validate_settings
        validate_settings(request,request.features)
    if request.method=='welch_anova':
        from .features.analytics.welch_anova_policy import validate_settings
        validate_settings(request)
    if request.method=='ks_2samp':
        from .features.analytics.ks_two_sample_scope import validate_settings
        validate_settings(request)
    if request.method=='gaussian_mixture':
        from .features.analytics.gaussian_mixture_policy import validate as validate_mixture
        validate_mixture(request,request.features or ['__default_numeric_features__'])
    if request.scenario_run_id:
        if request.method == 'vif':
            raise HTTPException(422, 'VIF requires predictor columns only and does not support tuning, scenarios, or model storage.')
        if filters or not request.scenario:
            raise HTTPException(422, 'Saved scenarios require scenario values and cannot override dataset filters.')
        from .features.analytics.scenarios import saved_result
        return saved_result(identifier, request)
    from .features.analytics.evaluation import enforce, annotate
    enforce(request)
    result = annotate(_run(identifier, request, filters), request)
    if request.execution_mode=='auto' and 'automatic_selection' not in result and request.method!='ruptures' and not result.get('column_results'):
        from .features.analytics.adaptive import Selection
        result['automatic_selection']=Selection('full',result['source_rows'],result['source_rows'],result['source_rows'],None).receipt()
    result['parameters']['execution_mode']=request.execution_mode
    from .result_basis import capture, input_snapshot
    definition = storage.definition(identifier)
    snapshot = input_snapshot(identifier, definition=definition)
    result['dataset_id'] = identifier
    from .features.analytics.scope import policy
    scope_request=request.model_copy(update={'features':result['parameters'].get('features',request.features)}) if request.method=='gaussian_mixture' else request
    result['execution_scope']={**policy(scope_request),'mode':request.execution_mode,'effective_mode':result.get('automatic_selection',{}).get('effective_mode',request.execution_mode),'selection':result.get('automatic_selection'),'population_rows':result.get('population_rows',result['source_rows']),'requested_sample_rows':request.sample_size if request.execution_mode=='sample' else None,'sampled_rows':result.get('sample_rows'),'used_rows':result['used_rows'],'excluded_rows':result['dropped_rows'],'sampling_method':result.get('automatic_selection',{}).get('strategy') if result.get('sampled') and request.execution_mode in {'auto','sample'} else 'reservoir without replacement, seed 42' if request.execution_mode=='sample' else None}
    result['provenance'] = {
        'schema_version': 1,
        'definition_sha256': hashlib.sha256(json.dumps(definition, sort_keys=True, default=str).encode()).hexdigest(),
        'seed': request.hyperparameters.seed,
        'versions': {name: importlib.metadata.version(name) for name in ('duckdb', 'numpy', 'scikit-learn')},
        'snapshot': True,
        'physical_version_id': snapshot[0],
        'dataset_pins': dict(storage._pins.get() or {}),
    }
    from .features.analytics.additional.catalog import get_spec
    additional=get_spec(request.method)
    if additional:
        result['provenance']['seed']=request.algorithm_parameters.get('seed',additional['controls'].get('seed',{}).get('default'))
        packages=['arch'] if request.method=='garch' else ['prophet'] if request.method=='prophet' else ['statsmodels'] if additional['family'] in {'forecast','mixed'} else ['xgboost-cpu'] if request.method.startswith('xgboost_') else ['lightgbm'] if request.method.startswith('lightgbm_') else ['catboost'] if request.method.startswith('catboost_') else ['umap-learn'] if request.method=='umap' else []
        result['provenance']['versions'].update({name:importlib.metadata.version(name) for name in packages})
    if request.method=='ruptures':result['provenance']['versions']['ruptures']=importlib.metadata.version('ruptures')
    if 'evaluation' in result:
        result['evaluation']['physical_version_id'] = result['provenance']['physical_version_id']
        result['evaluation']['dataset_pins'] = result['provenance']['dataset_pins']
        result['evaluation']['definition_sha256'] = result['provenance']['definition_sha256']
    if filters:
        result['filters'] = [item.model_dump() for item in filters]
        result['population_rows'] = result['source_rows']
        result['provenance']['scope'] = {
            'filters': result['filters'],
            'dataset_rows': _profile(identifier, request)['rows'],
            'population_rows': result['source_rows'],
        }
        result['notes'].insert(0, f'활성 필터 범위 {result["source_rows"]:,}행에 대한 분석입니다.')
    result['basis'] = capture(identifier, 'fixed_analysis', {**request.model_dump(), 'filters': [f.model_dump() for f in filters]}, result, snapshot=snapshot)
    if request.persist_model:
        from . import models
        training=request.model_copy(update={
            'features':result['parameters']['features'],
            'execution_mode':result.get('automatic_selection',{}).get('effective_mode','exact') if request.execution_mode in {'auto','sample'} else request.execution_mode,
            'sample_size':result.get('sample_rows') or request.sample_size})
        result.update(models.train(identifier, training))
        result['notes'].append('저장 모델은 고정된 원본 스냅샷의 학습 범위로 별도 재학습합니다. 위 평가 지표는 기존 분석 평가이며, 저장 모델의 전체행 출력은 파생 데이터셋에서 확인하세요.')
    return result


def _run(identifier, request: AnalysisConfig, filters=None, source_override=None, profile_override=None):
    value=_execute(identifier,request,filters,source_override,profile_override)
    if request.execution_mode in {'auto','latest','sample'}:
        value['parameters']['execution_mode']=request.execution_mode
        if request.method!='ruptures' and not value.get('column_results') and 'automatic_selection' not in value:
            from .features.analytics.adaptive import Selection
            value['automatic_selection']=Selection('full',value['source_rows'],value.get('used_rows') or value['source_rows'],value['source_rows'],None).receipt()
            if request.method in {'descriptive','correlation'}:value['automatic_selection'].update(eligible_rows=None,excluded_invalid_rows=None)
    return value


def _descriptive(source, profile, columns, request, filters):
    from .features.analytics.adaptive import annotate
    from .features.analytics.descriptive_summary import sample, summarize

    selection = ordinal = None
    with e.session() as connection:
        if filters:
            dtypes = {name: column['dtype'] for name, column in columns.items()}
            source = f'{source} WHERE {e.where(filters, dtypes)}'
            profile = {**profile, 'rows': e.rows(connection, f'SELECT count(*) AS n FROM {source}')[0]['n']}
        population = profile['rows']
        if request.execution_mode == 'sample':
            if filters and not population:
                raise HTTPException(422, '필터 범위에 분석할 행이 없습니다.')
            selection, ordinal = sample(connection, source, columns, request, profile)
            population = selection.selected
        rows, approximate = summarize(connection, source, columns, request.features, population, ordinal=ordinal)
    result = result_base({'rows': population}, request.model_copy(update={'execution_mode': 'exact'}))
    result['tables'] = [{'title': '기술 통계', 'columns': list(rows[0]), 'rows': rows}]
    result['notes'] = [
        ('선택 표본의 서버 집계' if selection else '전체 데이터의 서버 집계') + ' · 표준편차 ddof=1 · 결측/무한대 제외',
        '100,000행 초과 데이터의 사분위수는 t-digest 근사입니다.' if approximate else '정확한 사분위수',
        ('Distinct counts are approximate. ' if approximate else 'Distinct counts are exact. ') +
        'Non-numeric columns report counts, missingness, distinct counts and lexical/date ranges; numeric-only statistics are blank.',
    ]
    result['approximate_unique'] = result['approximate_quantiles'] = approximate
    return clean(annotate(result, selection, request) if selection else result)


def _profile(identifier, request):
    if request.method == 'descriptive':
        return storage.numeric_profile(storage.get(identifier, dimensions_only=True))
    return storage.metadata_profile(identifier)


def _execute(identifier, request: AnalysisConfig, filters=None, source_override=None, profile_override=None):
    if request.tuning.enabled and request.method not in {'logistic_classification','random_forest_classification','gradient_boosting_classification','autoregression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'}:
        raise HTTPException(422, 'This method does not support automatic parameter search.')
    profile=profile_override or _profile(identifier, request)
    columns={column['name']:column for column in profile['columns']}
    numeric=[name for name,column in columns.items() if column['numeric']]
    from .features.analytics.aggregate_handlers import get_handler
    from .features.analytics.ordered_handlers import get_handler as ordered_handler
    handler=get_handler(request.method) or ordered_handler(request.method)
    if handler is not None:
        handler.validate_roles(request,columns)
        source=source_override or e.source(identifier)
        with e.session() as connection:
            if filters:
                dtypes={name:column['dtype'] for name,column in columns.items()}
                source=f'SELECT * FROM ({source}) WHERE {e.where(filters,dtypes)}'
                count=e.rows(connection,f'SELECT count(*) AS n FROM ({source})')[0]['n']
                profile={**profile,'rows':count}
            return clean(handler.run_sql(connection,source,request,profile))
    from .features.analytics.feature_policy import INDEPENDENT,numeric_features,numeric_feature_count_error
    features=numeric_features(request,numeric)
    count_error=numeric_feature_count_error(request.method,features)
    if count_error:
        raise HTTPException(422,count_error)
    source=source_override
    if request.method=='descriptive':
        from .features.analytics.descriptive_order import source_ordered_features
        features=source_ordered_features(features,columns)
    request=request.model_copy(update={'features':features})
    from .features.analytics.column_batches import run_columns
    if request.method in INDEPENDENT and len(features)>1:
        return run_columns(request,lambda spec:_run(identifier,spec,filters,source_override,profile_override))
    allowed=columns if request.method=='descriptive' else set(numeric)
    if not features or any(name not in allowed for name in features): raise HTTPException(422,'분석할 수치형 열을 선택해 주세요.')
    if request.method=='descriptive':
        from .features.analytics.descriptive_summary import SAMPLE_FRAME_CELLS, SAMPLE_FRAME_COLUMNS
        wide_sample = request.execution_mode == 'sample' and (
            len(features) > SAMPLE_FRAME_COLUMNS or
            len(features) * min(profile['rows'], request.sample_size) > SAMPLE_FRAME_CELLS
        )
        native_full = request.execution_mode in {'auto','exact'}
        if native_full or wide_sample:
            relation=f'({source_override})' if source_override else e.source(identifier,as_relation=True)
            # Only a direct physical scan has a stable ordinal across projections.
            if native_full or relation.startswith('read_parquet('):
                return _descriptive(relation,profile,columns,request,filters)
            source=source_override or f'SELECT * FROM {relation}'
    source=source or e.source(identifier)
    from .advanced_analysis import REGRESSIONS, CHANGES
    if request.method in CHANGES | {'ruptures','autoregression'} and request.execution_mode == 'sample': raise HTTPException(422,'변화 탐지는 표본 순서 왜곡을 방지하기 위해 전체 분석만 지원합니다.')
    from .features.analytics.service import METHODS as new_methods
    extras=([request.target, *request.order_keys, request.event_column, request.group] if request.method in new_methods and request.method not in {'gaussian_mixture','ks_2samp','agglomerative_clustering','bootstrap_mean_ci','hdbscan'} else [])+([request.target] if request.method in REGRESSIONS or request.method in {'regression','regression_compare'} else [])+(request.order_keys if request.method in CHANGES else [])+([request.group] if request.method in {'ks_2samp','ttest','anova','mannwhitney','kruskal','levene'} else [])
    names=list(dict.fromkeys(features+[name for name in extras if name]))
    names=[name for name in names if name in columns]
    with e.session() as connection:
        if filters:
            dtypes = {name: column['dtype'] for name, column in columns.items()}
            source = f'SELECT * FROM ({source}) WHERE {e.where(filters, dtypes)}'
            count = e.rows(connection, f'SELECT count(*) AS n FROM ({source})')[0]['n']
            profile = {**profile, 'rows': count}
            if not count and (request.execution_mode == 'sample' or request.method not in {'descriptive', 'correlation'}):
                raise HTTPException(422, '필터 범위에 분석할 행이 없습니다.')
        if request.method in {'ecdf','qq'}:
            from .features.analytics.descriptive_distribution import run_sql
            return clean(run_sql(connection,source,request,profile))
        from .features.analytics.numeric_summary_handlers import get_handler as numeric_summary_handler
        summary=numeric_summary_handler(request.method)
        if summary is not None:
            return clean({**summary.run_sql(connection,source,request,profile),'engine':'duckdb'})
        validate_estimator(request,features)
        if request.execution_mode in {'auto','latest','sample'} or request.method in {'gaussian_mixture','ks_2samp','agglomerative_clustering','bootstrap_mean_ci','hdbscan'}:
            from .features.analytics.adaptive import prepare_sql, annotate as annotate_selection
            effective=request.model_copy(update={'execution_mode':'exact'})
            if request.method=='ruptures':
                from .features.analytics.adaptive import guard
                guard(request,profile['rows'])
                request=effective
            else:
                selected,selection=prepare_sql(connection,source,request,profile)
                if selection.strategy=='full':
                    request=effective
                else:
                    if request.method=='ks_2samp':
                        from .features.analytics.ks_two_sample_scope import frame_from_query
                        projection=','.join(f'{e.finite(name)} AS {e.ident(name)}' if name in features else e.ident(name) for name in names)
                        dtype=next(c['dtype'] for c in profile['columns'] if c['name']==request.group)
                        frame=frame_from_query(connection,f'SELECT {projection} FROM ({selected}) LIMIT {selection.selected+1}',request.group,dtype)
                    elif request.method in {'agglomerative_clustering','bootstrap_mean_ci','hdbscan'}:
                        projection=','.join(f'{e.finite(name)} AS {e.ident(name)}' for name in features)
                        frame=connection.execute(f'SELECT {projection} FROM ({selected}) LIMIT {selection.selected+1}').fetchdf()
                    else:
                        frame=connection.execute(f'SELECT {",".join(e.ident(name) for name in names)} FROM ({selected}) LIMIT {selection.selected+1}').fetchdf()
                    return clean(annotate_selection(run_frame(frame,effective),selection,request,frame))
        result=result_base(profile,request)
        if request.method=='correlation' and request.correlation=='pearson':
            if len(features)<2: raise HTTPException(422,'수치형 열을 2개 이상 선택해 주세요.')
            terms=[]
            for i,a in enumerate(features):
                for j,b in enumerate(features[i:],i):
                    count=f'count(CASE WHEN {e.finite(a)} IS NOT NULL AND {e.finite(b)} IS NOT NULL THEN 1 END)'
                    terms.extend([f'CASE WHEN {count}>=3 THEN corr({e.finite(a)},{e.finite(b)}) END AS c{i}_{j}',f'{count} AS n{i}_{j}'])
            record=e.rows(connection,'SELECT '+','.join(terms)+f' FROM ({source})')[0]
            rows=[];counts=[];plot=[]
            for i,col in enumerate(features):
                row={'column':col};pair_counts={'column':col}
                for j,other in enumerate(features):
                    value=record[f'c{min(i,j)}_{max(i,j)}'];value=min(1.,max(-1.,value)) if value is not None and math.isfinite(value) else None
                    n=record[f'n{min(i,j)}_{max(i,j)}']
                    row[other]=value;pair_counts[other]=n;plot.append([j,i,value,n])
                rows.append(row);counts.append(pair_counts)
            result['tables']=[table('상관계수',rows),table('Pairwise observation counts',counts)]
            result['plot']={'kind':'heatmap','correlation_matrix':True,'labels':features,'data':plot}
            result['notes']=['전체 행의 열 쌍별 유효 관측값 · Pearson 상관계수 · 유효 쌍 3개 미만 또는 상수 변수는 null']
            return clean(result)
        if request.method=='anova':
            from .features.analytics.classical_anova import run_sql as classical_anova
            return clean(classical_anova(connection,source,request,profile,result))
        if request.method in {'ttest','anova'}:
            if request.group not in {col['name'] for col in profile['columns']} or request.group in features: raise HTTPException(422,'범주형 집단 구분 열을 선택해 주세요.')
            v=e.finite(features[0]);g=e.ident(request.group)
            if request.method=='ttest':
                from .features.analytics.sql_mean_summary import collect
                rows,summaries=collect(connection,source,features[0],request.group)
            else:
                rows=e.rows(connection,f'SELECT CAST({g} AS VARCHAR) AS "group",count({v}) AS count,avg({v}) AS mean,stddev_samp({v}) AS std FROM ({source}) WHERE {g} IS NOT NULL GROUP BY {g} ORDER BY {g} LIMIT 21')
            if request.method=='ttest' and len(rows)!=2: raise HTTPException(422,'Welch t 검정에는 정확히 두 집단이 필요합니다.')
            if not 2<=len(rows)<=20 or any(row['count']<2 for row in rows): raise HTTPException(422,'2~20집단이며 집단별 유효 관측값이 2개 이상이어야 합니다.')
            if request.method!='ttest' and all(not row['std'] for row in rows): raise HTTPException(422,'집단 내 변동이 없습니다.')
            n=sum(row['count'] for row in rows)
            if request.method=='ttest':
                from .features.analytics.mean_inference import welch
                receipt=welch(*summaries,confidence_level=request.confidence_level)
                receipt.update(first_group=rows[0]['group'],second_group=rows[1]['group'],feature=features[0])
                statistic,p=receipt['statistic'],receipt['p_value']
            else:
                mean=sum(row['mean']*row['count'] for row in rows)/n
                between=sum(row['count']*(row['mean']-mean)**2 for row in rows)
                within=sum((row['count']-1)*row['std']**2 for row in rows)
                statistic=(between/(len(rows)-1))/(within/(n-len(rows)));p=stats.f.sf(statistic,len(rows)-1,n-len(rows))
            result.update(used_rows=n,dropped_rows=profile['rows']-n,tables=[table('집단별 요약',rows)],metrics=[{'label':'검정 통계량','value':statistic},{'label':'p-value','value':p}],notes=['전체 데이터에서 집단별 충분통계량으로 계산 · 첫 번째 선택 변수 사용 · 독립성·표본 추출·분포 가정은 사용자가 검토해야 합니다.'])
            if request.method=='ttest':
                from .features.analytics.mean_result import attach
                attach(result,receipt)
            return clean(result)
        if request.method=='regression': return regression(connection,source,profile,request)
        if profile['rows']>100000 and request.method!='ruptures':
            if request.method in {'kmeans','pca'}: return incremental(connection,source,profile,request)
            from .features.analytics.scope import policy
            if not policy(request)['sampling']:raise HTTPException(422,'Whole-data execution is limited to 100,000 source rows. Prepare a smaller contiguous time window or a scientifically defined cohort; random sampling is not supported.')
            raise HTTPException(422,'이 알고리즘의 전체 데이터 학습은 100,000행 이하에서 지원합니다. 명시적인 표본 모드를 선택해 주세요. 대규모 K-Means/PCA는 배치 스트리밍을 지원합니다.')
        if request.method=='ruptures':
            from .features.analytics.change_points import ordered_source, input_rows, validate, annotate_window, WINDOW_NOTE
            population=profile['rows']
            validate(request,input_rows(request.change_points,population),len(features))
            source=ordered_source(connection,source,request,{c['name']:c for c in profile['columns']})
            frame=connection.execute(f'SELECT {",".join(e.ident(name) for name in names)} FROM ({source}) LIMIT 20001').fetchdf()
            value=run_frame(frame,request)
            # run_frame sees only the bounded window; retain the full filtered population.
            value['notes']=[note for note in value['notes'] if note!=WINDOW_NOTE]
            return {**annotate_window(value,population,request),'engine':'duckdb','sampled':False}
        # Only bounded training data is converted to a dataframe.
        frame=connection.execute(f'SELECT {",".join(e.ident(name) for name in names)} FROM ({source}) LIMIT 100001').fetchdf()
        if len(frame)>100000: raise HTTPException(422,'학습 한도를 초과했습니다. 표본 모드를 사용해 주세요.')
        return {**run_frame(frame,request),'engine':'duckdb','sampled':False}


def regression(connection,source,profile,request):
    from .features.analytics.streamed_ols import run
    return clean(run(connection,source,profile,request))


def incremental(connection,source,profile,request):
    from .features.analytics.estimators import validate_incremental_options
    validate_incremental_options(request)
    features=request.features
    if len(features)<1: raise HTTPException(422,'한 개 이상의 수치형 변수를 선택해 주세요.')
    values=[e.finite(col) for col in features]
    valid=' AND '.join(f'{value} IS NOT NULL' for value in values)
    base=f'SELECT {",".join(f"{v} AS {e.ident(col)}" for v,col in zip(values,features))} FROM ({source}) WHERE {valid}'
    from .features.analytics.stable_coordinates import transform_portable
    from .features.analytics.sql_preprocessing import fit_sql as preprocessing_sql,count_unique
    fitted=preprocessing_sql(connection,source,features)
    base=fitted['base'];preprocessing=fitted['state']
    bounds={'n':fitted['rows']};summary={'n':fitted['rows']}
    if bounds['n']<max(5,request.k if request.method=='kmeans' else 5):raise HTTPException(422,'Insufficient complete rows for incremental training.')
    if all(fitted['constant']):raise HTTPException(422,'Selected features have no variation.')
    if request.method=='kmeans' and request.k>count_unique(connection,source,features,fitted=fitted):
        raise HTTPException(422,'Cluster count cannot exceed distinct observations after Float64 preprocessing.')
    model=MiniBatchKMeans(**kmeans_options(request,True)) if request.method=='kmeans' else IncrementalPCA(n_components=request.hyperparameters.pca_components,batch_size=request.hyperparameters.batch_size)
    def batches():
        reader=connection.execute(base).fetch_record_batch(rows_per_batch=request.hyperparameters.batch_size)
        for batch in reader:
            raw=np.column_stack([batch.column(i).to_numpy(zero_copy_only=False) for i in range(len(features))])
            yield raw,transform_portable(raw,preprocessing)
    trained_rows=0
    minimum=request.k if request.method=='kmeans' else request.hyperparameters.pca_components
    passes=request.hyperparameters.kmeans_batch_passes if request.method=='kmeans' else 1
    for epoch in range(passes):
        pending=None
        for raw,scaled in batches():
            if pending is None:pending=scaled
            elif len(scaled)<minimum:pending=np.concatenate([pending,scaled])
            else:
                model.partial_fit(pending);trained_rows+=len(pending);pending=scaled
        if pending is not None:model.partial_fit(pending);trained_rows+=len(pending)
    row_name='source_row'
    while row_name in features: row_name='_'+row_name
    cluster_name='analysis_cluster'
    while cluster_name in features or cluster_name==row_name: cluster_name='_'+cluster_name
    groups={};output=[];points=[];inertia=0.;ordinal=0
    for raw,scaled in batches():
        if request.method=='kmeans':
            labels=model.predict(scaled)
            inertia+=float(((scaled-model.cluster_centers_[labels])**2).sum())
            for key,value in zip(*np.unique(labels,return_counts=True)): groups[int(key)]=groups.get(int(key),0)+int(value)
            for i in range(min(len(raw),max(0,1000-len(output)))): output.append({row_name:ordinal+i+1,**dict(zip(features,map(float,raw[i]))),cluster_name:int(labels[i])})
            for i in range(min(len(raw),max(0,5000-len(points)))): points.append({'x':float(raw[i,0]),'y':0.0 if raw.shape[1]==1 else float(raw[i,1]),'group':str(labels[i]),'size':1})
        else:
            projected=model.transform(scaled)
            for i in range(min(len(raw),max(0,5000-len(points)))): points.append({'x':float(projected[i,0]),'y':0.0 if projected.shape[1]==1 else float(projected[i,1]),'group':'PCA','size':1})
        ordinal+=len(raw)
    result=result_base(profile,request)
    record_estimator(result,model,batch=True,passes=passes)
    result['preprocessing']={'kind':'portable_affine_standardization','features':features,'fit_rows':bounds['n'],'scope':'full_complete_source','streaming':True,**preprocessing}
    result.update(training_rows=trained_rows,used_rows=summary['n'],dropped_rows=profile['rows']-summary['n'],plot={'kind':'scatter','data':points},notes=[f'전체 유효 행을 {request.hyperparameters.batch_size:,}행 배치로 처리 · 원본 범위 전처리 후 정규화 좌표의 평균/표준편차로 표준화 · 그림은 처음 5,000개 유효 행 · {row_name}는 유효 행 처리 순서입니다.'])
    strip=len(features)==1 if request.method=='kmeans' else model.components_.shape[0]==1
    xlabel=features[0] if request.method=='kmeans' else 'PC1'
    result['plot'].update(x_label=xlabel,y_label='Display strip (not a measured variable)' if strip else features[1] if request.method=='kmeans' else 'PC2')
    if strip:result['plot']['projection']={'kind':'one_dimensional_strip','coordinate_count':1,'axes':[xlabel],'y_display_only':True}
    from .features.analytics.mining_projection import annotate
    annotate(result)
    if request.method=='kmeans':
        result['algorithm']='MiniBatchKMeans';result['notes'].append('대용량에서는 MiniBatchKMeans를 사용합니다. 전체 Lloyd K-Means와 동일한 중심을 보장하지 않습니다.')
        result['metrics']=[{'label':'군집 수','value':len(groups)},{'label':'Inertia','value':inertia}]
        result['tables']=[table('군집별 행 수',[{'group':key,'count':value} for key,value in sorted(groups.items())]),table('행별 결과 (처음 1,000개 유효 행)',output)]
    else:
        result['algorithm']='IncrementalPCA';result['notes'].append('IncrementalPCA는 배치 근사이며 전체 SVD PCA와 동일한 성분을 보장하지 않습니다.')
        result['metrics']=[{'label':f'PC{j+1} 설명 분산','value':float(v)} for j,v in enumerate(model.explained_variance_ratio_)]
        result['tables']=[table('성분 가중치',[{'feature':name,**{f'PC{j+1}':float(v[i]) for j,v in enumerate(model.components_)}} for i,name in enumerate(features)])]
    return clean(result)
