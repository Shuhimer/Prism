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
    definition = storage.definition(identifier)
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
        'physical_version_id': storage.resolve_identifier(identifier),
        'dataset_pins': dict(storage._pins.get() or {}),
    }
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
            'dataset_rows': storage.get(identifier)['rows'],
            'population_rows': result['source_rows'],
        }
        result['notes'].insert(0, f'활성 필터 범위 {result["source_rows"]:,}행에 대한 분석입니다.')
    from .result_basis import capture
    result['basis'] = capture(identifier, 'fixed_analysis', {**request.model_dump(), 'filters': [f.model_dump() for f in filters]}, result)
    if request.persist_model:
        from . import models
        training=request.model_copy(update={'execution_mode':result.get('automatic_selection',{}).get('effective_mode','exact') if request.execution_mode in {'auto','sample'} else request.execution_mode,'sample_size':result.get('sample_rows') or request.sample_size})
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


def _execute(identifier, request: AnalysisConfig, filters=None, source_override=None, profile_override=None):
    if request.tuning.enabled and request.method not in {'logistic_classification','random_forest_classification','gradient_boosting_classification','autoregression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'}:
        raise HTTPException(422, 'This method does not support automatic parameter search.')
    profile=profile_override or storage.get(identifier)
    numeric=[col['name'] for col in profile['columns'] if col['numeric']]
    from .features.analytics.aggregate_handlers import get_handler
    from .features.analytics.ordered_handlers import get_handler as ordered_handler
    handler=get_handler(request.method) or ordered_handler(request.method)
    if handler is not None:
        handler.validate_roles(request,{c['name']:c for c in profile['columns']})
        source=source_override or e.source(identifier)
        with e.session() as connection:
            if filters:
                columns={c['name']:c['dtype'] for c in profile['columns']}
                source=f'SELECT * FROM ({source}) WHERE {e.where(filters,columns)}'
                count=e.rows(connection,f'SELECT count(*) AS n FROM ({source})')[0]['n']
                profile={**profile,'rows':count}
            return clean(handler.run_sql(connection,source,request,profile))
    features=list(dict.fromkeys([request.target] if request.method=='kaplan_meier' else request.features or numeric[:8]))
    request=request.model_copy(update={'features':features})
    from .features.analytics.feature_policy import INDEPENDENT,feature_policy
    from .features.analytics.column_batches import run_columns
    if request.method in INDEPENDENT and len(features)>1:
        return run_columns(request,lambda spec:_run(identifier,spec,filters,source_override,profile_override))
    if not features or any(col not in ({c['name'] for c in profile['columns']} if request.method=='descriptive' else numeric) for col in features): raise HTTPException(422,'분석할 수치형 열을 선택해 주세요.')
    policy=feature_policy(request.method)
    if policy['mode'] in {'paired','ordered'} and len(features)!=policy['maximum']:
        raise HTTPException(422,policy['description'])
    source=source_override or e.source(identifier)
    from .advanced_analysis import REGRESSIONS, CHANGES
    if request.method in CHANGES | {'ruptures','autoregression'} and request.execution_mode == 'sample': raise HTTPException(422,'변화 탐지는 표본 순서 왜곡을 방지하기 위해 전체 분석만 지원합니다.')
    from .features.analytics.service import METHODS as new_methods
    extras=([request.target, *request.order_keys, request.event_column, request.group] if request.method in new_methods and request.method not in {'gaussian_mixture','ks_2samp','agglomerative_clustering','bootstrap_mean_ci','hdbscan'} else [])+([request.target] if request.method in REGRESSIONS or request.method in {'regression','regression_compare'} else [])+(request.order_keys if request.method in CHANGES else [])+([request.group] if request.method in {'ks_2samp','ttest','anova','mannwhitney','kruskal','levene'} else [])
    names=list(dict.fromkeys(features+[name for name in extras if name]))
    available={col['name'] for col in profile['columns']}
    names=[name for name in names if name in available]
    with e.session() as connection:
        if filters:
            columns = {col['name']: col['dtype'] for col in profile['columns']}
            source = f'SELECT * FROM ({source}) WHERE {e.where(filters, columns)}'
            count = e.rows(connection, f'SELECT count(*) AS n FROM ({source})')[0]['n']
            profile = {**profile, 'rows': count}
            if not count and (request.execution_mode == 'sample' or request.method not in {'descriptive', 'correlation'}):
                raise HTTPException(422, '필터 범위에 분석할 행이 없습니다.')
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
        if request.method=='descriptive':
            quantile='approx_quantile' if profile['rows']>100000 else 'quantile_cont'
            rows=[];dtypes={c['name']:c['dtype'] for c in profile['columns']}
            for offset in range(0,len(features),48):
                batch=features[offset:offset+48];terms=[]
                for i,col in enumerate(batch):
                    v=e.finite(col) if col in numeric else f'CAST({e.ident(col)} AS VARCHAR)'
                    expressions={'count':f'count({v})','unique':f'approx_count_distinct({v})','min':f'min({v})','max':f'max({v})'}
                    if col in numeric:expressions.update({'mean':f'avg({v})','std':f'stddev_samp({v})','25':f'{quantile}({v},0.25)','50':f'{quantile}({v},0.5)','75':f'{quantile}({v},0.75)','skewness':f'skewness({v})'})
                    for key,expr in expressions.items():terms.append(f'{expr} AS {key if not key.isdigit() else "q"+key}_{i}')
                record=e.rows(connection,f'SELECT {",".join(terms)} FROM ({source})')[0]
                for i,col in enumerate(batch):
                    row={'column':col,'dtype':dtypes[col]}
                    for key in ['count','unique','mean','std','min','25','50','75','max','skewness']:row[key+'%' if key.isdigit() else key]=record.get(f'{key if not key.isdigit() else "q"+key}_{i}')
                    row['missing']=profile['rows']-row['count'];rows.append(row)
            result['tables']=[{'title':'기술 통계','columns':list(rows[0]),'rows':rows}]
            result['notes']=['전체 데이터의 서버 집계 · 표준편차 ddof=1 · 결측/무한대 제외', '100,000행 초과 데이터의 사분위수는 t-digest 근사입니다.' if quantile=='approx_quantile' else '정확한 사분위수']
            result['notes'].append('Distinct counts are approximate. Non-numeric columns report counts, missingness, distinct counts and lexical/date ranges; numeric-only statistics are blank.')
            result['approximate_unique']=True
            result['approximate_quantiles']=quantile=='approx_quantile'
            return clean(result)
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
                    row[other]=value;pair_counts[other]=record[f'n{min(i,j)}_{max(i,j)}'];plot.append([j,i,value])
                rows.append(row);counts.append(pair_counts)
            result['tables']=[table('상관계수',rows),table('Pairwise observation counts',counts)]
            result['plot']={'kind':'heatmap','labels':features,'data':plot}
            result['notes']=['전체 행의 열 쌍별 유효 관측값 · Pearson 상관계수 · 유효 쌍 3개 미만 또는 상수 변수는 null']
            return clean(result)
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
    names={col['name'] for col in profile['columns'] if col['numeric']}
    if request.target not in names or request.target in request.features: raise HTTPException(422,'설명 변수와 다른 수치형 목표 변수를 선택해 주세요.')
    features=request.features
    values=[e.finite(col) for col in features];target=e.finite(request.target)
    valid=' AND '.join(f'{value} IS NOT NULL' for value in values+[target])
    base=f'SELECT * FROM ({source}) WHERE {valid}'
    h=request.hyperparameters
    # Hash membership is deterministic within the recorded DuckDB version.
    # Equal predictor/target tuples stay together; fractions are approximate.
    split=f'hash({h.seed},{",".join(values+[target])})%1000000'
    threshold=round(h.test_size*1000000)
    counts=e.rows(connection,f'SELECT count(*) AS n,count(*) FILTER (WHERE {split}>={threshold}) AS train,count(*) FILTER (WHERE {split}<{threshold}) AS test FROM ({base})')[0]
    if counts['n']<max(5,len(features)+2): raise HTTPException(422,'회귀 분석에 사용할 유효 데이터가 부족합니다.')
    holdout=counts['n']>=20 and counts['train']>=len(features)+2 and counts['test']>=2
    train=f'SELECT * FROM ({base})'+(f' WHERE {split}>={threshold}' if holdout else '')
    test=f'SELECT * FROM ({base})'+(f' WHERE {split}<{threshold}' if holdout else '')
    terms=[f'avg({target}) AS my',f'var_pop({target}) AS vy']
    for i,x in enumerate(values):
        terms += [f'avg({x}) AS m{i}',f'covar_pop({x},{target}) AS cy{i}']
        terms += [f'covar_pop({x},{y}) AS c{i}_{j}' for j,y in enumerate(values)]
    summary=e.rows(connection,f'SELECT {",".join(terms)} FROM ({train})')[0]
    if not summary['vy']: raise HTTPException(422,'목표 변수에 변동이 없습니다.')
    matrix=np.array([[summary[f'c{i}_{j}'] for j in range(len(values))] for i in range(len(values))],dtype=float)
    # Normalize before solving: raw covariance can erase valid small-unit
    # directions through the SVD cutoff (e.g. currency vs. proportions).
    scales=np.sqrt(np.maximum(np.diag(matrix),0))
    active=scales>0
    coefficients=np.zeros(len(values))
    correlation=matrix[np.ix_(active,active)]/np.outer(scales[active],scales[active])
    rhs=np.array([summary[f'cy{i}'] for i in range(len(values))])[active]/scales[active]
    coefficients[active]=(np.linalg.pinv(correlation,hermitian=True)@rhs)/scales[active]
    intercept=summary['my']-sum(summary[f'm{i}']*coefficient for i,coefficient in enumerate(coefficients))
    prediction=e.literal(float(intercept))+'+'+'+'.join(f'({e.literal(float(coefficient))}*{x})' for coefficient,x in zip(coefficients,values))
    score=e.rows(connection,f'SELECT avg(pow({target}-({prediction}),2)) AS mse,var_pop({target}) AS variance FROM ({test})')[0]
    points=e.rows(connection,f'SELECT {target} AS x,({prediction}) AS y,1 AS size,\'예측\' AS "group" FROM ({test}) LIMIT 5000')
    result=result_base(profile,request)
    result['applied_parameters']={'estimator':'OLS sufficient statistics','parameters':{'fit_intercept':True}}
    result.update(used_rows=counts['n'],dropped_rows=profile['rows']-counts['n'],metrics=[{'label':'R²','value':1-score['mse']/score['variance'] if score['variance'] else None},{'label':'RMSE','value':math.sqrt(score['mse'])}],tables=[table('회귀 계수',[{'feature':'절편','coefficient':float(intercept)}]+[{'feature':name,'coefficient':float(value)} for name,value in zip(features,coefficients)])],plot={'kind':'scatter','data':points},notes=['전체 유효 행의 평균·공분산 충분통계량으로 OLS 계산 · 원본 전체를 Python에 적재하지 않습니다.', f'결정적 hash 홀드아웃 약 {h.test_size:.0%} 평가 · seed={h.seed}' if holdout else '학습 데이터 평가 · 홀드아웃 표본 부족', 'X=실제값, Y=예측값 · 계수의 유의성 검정은 포함하지 않습니다.'])
    from .features.analytics.evaluation import record
    record(result, request, kind='holdout' if holdout else 'training',
           split='deterministic_hash_holdout' if holdout else 'resubstitution',
           train_rows=counts['train'] if holdout else counts['n'],
           test_rows=counts['test'] if holdout else counts['n'], seed=h.seed,
           requested_test_fraction=h.test_size, hash_algorithm='duckdb_hash_mod_1000000',
           reason=None if holdout else 'insufficient_hash_holdout',
           membership='Equal predictor/target tuples share a partition; requested fraction is approximate.')
    from .features.analytics.streamed_residual_diagnostics import build as residual_build
    from .features.analytics.evaluation import public_evaluation
    result['diagnostics']=residual_build(connection,test,target,prediction,evaluation=public_evaluation(result.get('evaluation')))
    bounds=e.rows(connection,'SELECT '+','.join(f'min({v}) AS lo{i},max({v}) AS hi{i}' for i,v in enumerate(values))+f' FROM ({train})')[0]
    result['simulation']={'version':1,'kind':'linear','classification':False,'features':features,'target':request.target,'mean':[0.0]*len(features),'scale':[1.0]*len(features),'baseline':[float(summary[f"m{i}"]) for i in range(len(features))],'minimum':[bounds[f"lo{i}"] for i in range(len(features))],'maximum':[bounds[f"hi{i}"] for i in range(len(features))],'coef':coefficients.tolist(),'intercept':float(intercept)}
    from .features.analytics.input_support import from_moments
    result['simulation']['input_support'] = from_moments(
        counts['train'] if holdout else counts['n'],
        [summary[f'm{i}'] for i in range(len(values))], matrix)
    return clean(result)


def incremental(connection,source,profile,request):
    features=request.features
    if len(features)<2: raise HTTPException(422,'두 개 이상의 수치형 변수를 선택해 주세요.')
    values=[e.finite(col) for col in features]
    valid=' AND '.join(f'{value} IS NOT NULL' for value in values)
    base=f'SELECT {",".join(f"{v} AS {e.ident(col)}" for v,col in zip(values,features))} FROM ({source}) WHERE {valid}'
    terms=['count(*) AS n']+[f'avg({e.ident(col)}) AS m{i},stddev_pop({e.ident(col)}) AS s{i}' for i,col in enumerate(features)]
    summary=e.rows(connection,f'SELECT {",".join(terms)} FROM ({base})')[0]
    if summary['n']<max(5,request.k if request.method=='kmeans' else 5): raise HTTPException(422,'유효한 학습 행이 부족합니다.')
    means=np.array([summary[f'm{i}'] for i in range(len(features))]);scales=np.array([summary[f's{i}'] or 1 for i in range(len(features))])
    if all(not summary[f's{i}'] for i in range(len(features))): raise HTTPException(422,'변수에 변동이 없습니다.')
    model=MiniBatchKMeans(**kmeans_options(request,True)) if request.method=='kmeans' else IncrementalPCA(n_components=request.hyperparameters.pca_components,batch_size=request.hyperparameters.batch_size)
    def batches():
        reader=connection.execute(base).fetch_record_batch(rows_per_batch=request.hyperparameters.batch_size)
        for batch in reader:
            raw=np.column_stack([batch.column(i).to_numpy(zero_copy_only=False) for i in range(len(features))])
            yield raw,(raw-means)/scales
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
            for i in range(min(len(raw),max(0,5000-len(points)))): points.append({'x':float(raw[i,0]),'y':float(raw[i,1]),'group':str(labels[i]),'size':1})
        else:
            projected=model.transform(scaled)
            for i in range(min(len(raw),max(0,5000-len(points)))): points.append({'x':float(projected[i,0]),'y':float(projected[i,1]),'group':'PCA','size':1})
        ordinal+=len(raw)
    result=result_base(profile,request)
    record_estimator(result,model,batch=True,passes=passes)
    result.update(training_rows=trained_rows,used_rows=summary['n'],dropped_rows=profile['rows']-summary['n'],plot={'kind':'scatter','data':points},notes=[f'전체 유효 행을 {request.hyperparameters.batch_size:,}행 배치로 처리 · 전체 데이터의 평균/표준편차로 표준화 · 그림은 처음 5,000개 유효 행 · {row_name}는 유효 행 처리 순서입니다.'])
    if request.method=='kmeans':
        result['algorithm']='MiniBatchKMeans';result['notes'].append('대용량에서는 MiniBatchKMeans를 사용합니다. 전체 Lloyd K-Means와 동일한 중심을 보장하지 않습니다.')
        result['metrics']=[{'label':'군집 수','value':len(groups)},{'label':'Inertia','value':inertia}]
        result['tables']=[table('군집별 행 수',[{'group':key,'count':value} for key,value in sorted(groups.items())]),table('행별 결과 (처음 1,000개 유효 행)',output)]
    else:
        result['algorithm']='IncrementalPCA';result['notes'].append('IncrementalPCA는 배치 근사이며 전체 SVD PCA와 동일한 성분을 보장하지 않습니다.')
        result['metrics']=[{'label':f'PC{j+1} 설명 분산','value':float(v)} for j,v in enumerate(model.explained_variance_ratio_)]
        result['tables']=[table('성분 가중치',[{'feature':name,**{f'PC{j+1}':float(v[i]) for j,v in enumerate(model.components_)}} for i,name in enumerate(features)])]
    return clean(result)
