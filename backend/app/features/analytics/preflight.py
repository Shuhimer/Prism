"""Read-only validation of selected observations before a training job is submitted."""
from collections import OrderedDict
from contextlib import contextmanager
from functools import cache
from threading import RLock
import time
from ... import storage, engine as e
from .group_contracts import group_count_label, group_measurement_statistics, grouped_outcome, source_group_predicate
from .scope import policy, NORMALITY_WARNING

# Immutable source paths/version IDs are part of SQL; short TTL also bounds externally changed files.
_cache=OrderedDict()
_cache_lock=RLock()
_inflight={}
_MAX_INFLIGHT=256


@contextmanager
def _scan_flight(key):
    """Lease only the exact query's lock; overflow proceeds without coalescing."""
    with _cache_lock:
        flight=_inflight.get(key)
        if flight is None and len(_inflight)<_MAX_INFLIGHT:
            flight={'lock':RLock(),'users':0}
            _inflight[key]=flight
        if flight is not None:flight['users']+=1
    if flight is None:
        yield
        return
    try:
        with flight['lock']:
            yield
    finally:
        with _cache_lock:
            flight['users']-=1
            if not flight['users'] and _inflight.get(key) is flight:
                del _inflight[key]


def _cached_scan(key):
    with _cache_lock:
        entry=_cache.get(key)
        if entry and time.monotonic()-entry[0]<30:
            _cache.move_to_end(key)
            return entry[1]
    return None


def scan(connection,query):
    from ...cluster.context import identity
    principal=identity();key=(principal.workspace,principal.subject,query)
    cached=_cached_scan(key)
    if cached is not None:return cached
    # Unrelated queries/principals never share a flight lock. Active flights
    # are bounded and disappear after their final caller, including on error.
    with _scan_flight(key):
        cached=_cached_scan(key)
        if cached is not None:return cached
        result=e.rows(connection,query)
        with _cache_lock:
            _cache[key]=(time.monotonic(),result);_cache.move_to_end(key)
            while len(_cache)>256:_cache.popitem(last=False)
        return result
from ...advanced_analysis import REGRESSIONS, CHANGES
from .sample_requirements import complete_row_minimum

CLASSIFIERS={'logistic_classification','random_forest_classification','gradient_boosting_classification'}
GROUPED={'welch_anova','ks_2samp','ttest','anova','mannwhitney','kruskal','levene'}
MINING={'kmeans','pca','dbscan','isolation_forest','lof'}


def _grouped_preflight(connection, source, columns, method, group, feature, where):
    """Check group membership and within-group spread on the execution cohort."""
    label=e.ident(group)
    group_valid=where if method=='ks_2samp' else source_group_predicate(method,group,columns[group])
    aggregates=','.join(f'{term} AS {name}' for name,term in group_measurement_statistics(method,feature).items())
    groups=scan(connection,f'SELECT {aggregates} FROM {source} WHERE {group_valid} GROUP BY {label} LIMIT 21')
    errors,warnings=grouped_outcome(method,groups)
    return errors,warnings,sum(item['n'] for item in groups) if len(groups)<21 else None


@storage.pinned_entry
@storage.metadata_entry
def check(identifier,request,source_override=None,profile_override=None,*,_frame_ols=False):
    from .evaluation import validation_policy
    validation = validation_policy(request)
    profile=profile_override or storage.metadata_profile(identifier);columns={c['name']:c for c in profile['columns']}
    @cache
    def dataset_source():
        # Schema-only or invalid settings do not need the physical query tree.
        # Keep construction local to this pinned, authorized operation.
        return source_override or e.source(identifier)
    features=list(dict.fromkeys(request.features));method=request.method;errors=list(validation['errors']);warnings=list(validation['warnings']);scope=policy(request)
    class_details={};processed_details={};ols_details={}
    if method=='gaussian_mixture':scope=policy(request.model_copy(update={'features':features}))
    from .feature_policy import INDEPENDENT,feature_policy
    if method=='hdbscan':
        from .density_hierarchy_preflight import check as check_density_hierarchy
        with e.session() as connection:
            checked=check_density_hierarchy(connection,dataset_source(),request,profile)
        return {**checked,'scope':scope,'feature_policy':feature_policy(method)}
    if method=='agglomerative_clustering':
        from .agglomerative_preflight import check as check_agglomerative
        with e.session() as connection:
            checked=check_agglomerative(connection,dataset_source(),request,profile)
        return {**checked,'scope':scope,'feature_policy':feature_policy(method)}
    from .aggregate_handlers import get_handler
    from .ordered_handlers import get_handler as ordered_handler
    handler=get_handler(method) or ordered_handler(method)
    if handler is not None:
        with e.session() as connection:
            checked=handler.preflight(connection,dataset_source(),request,profile)
        return {**checked,'scope':scope,'feature_policy':feature_policy(method)}
    if method=='kaplan_meier':features=[request.target]
    if method in INDEPENDENT and len(features)>1:
        if method=='bootstrap_mean_ci':
            from .bootstrap_policy import family_scope
            with family_scope(len(features)):
                checks=[{'column':name,**check(identifier,request.model_copy(update={'features':[name]}),source_override,profile_override)} for name in features]
        else:
            checks=[{'column':name,**check(identifier,request.model_copy(update={'features':[name]}),source_override,profile_override)} for name in features]
        valid=any(item['valid'] for item in checks)
        failed=[f'{item["column"]}: '+ '; '.join(item['errors']) for item in checks if not item['valid']]
        contrast_family=None
        if method=='welch_anova' and getattr(request,'welch_contrasts','none')=='all_pairs':
            template=next((item['contrast_family'] for item in checks if item.get('contrast_family')),None)
            if template:
                contrast_family={**template,'feature_count':len(features),'requested_comparisons':len(features)*template['pairs_per_feature'],'eligible_comparisons':sum(item.get('contrast_family',{}).get('eligible_comparisons',0) for item in checks)}
                for item in checks:
                    if item.get('contrast_family'):item['contrast_family']={**contrast_family,'column_eligible_comparisons':item['contrast_family'].get('eligible_comparisons',0)}
        return {**({'contrast_family':contrast_family} if contrast_family else {}),'valid':valid,'errors':[] if valid else failed,'warnings':list(dict.fromkeys(w for item in checks if item['valid'] for w in item['warnings']))+(failed if valid else []),
            'valid_rows':None,'scope':scope,'column_checks':checks,'feature_policy':feature_policy(method)}

    if method in {'ecdf','qq'}:
        from .descriptive_distribution import preflight as distribution_preflight
        with e.session() as connection:
            checked=distribution_preflight(connection,dataset_source(),request,profile)
        return {**checked,'scope':scope,'feature_policy':feature_policy(method)}
    if method=='bootstrap_mean_ci':
        from .bootstrap_preflight import check as check_bootstrap
        with e.session() as connection:
            checked=check_bootstrap(connection,dataset_source(),request,profile)
        return {**checked,'scope':scope,'feature_policy':feature_policy(method)}
    from .numeric_summary_handlers import get_handler as numeric_summary_handler
    summary=numeric_summary_handler(method)
    if summary is not None:
        with e.session() as connection:
            checked=summary.preflight(connection,dataset_source(),request.model_copy(update={'features':features}),profile)
        return {**checked,'scope':scope,'feature_policy':feature_policy(method)}

    def require(ok,message):
        if not ok:errors.append(message)
    require(bool(features),'Select at least one numeric feature.')
    require(all(c in columns and (method=='descriptive' or columns[c]['numeric']) for c in features),'Every selected column must exist.' if method=='descriptive' else 'Every selected feature must have a numeric type. Convert text columns in data preparation first.')
    if method in {'correlation','kendall','hotelling','association_rules','vif'}:require(len(features)>=2,'Select at least two numeric features.')
    if method=='vif':require(len(request.features)==len(features),'Select distinct numeric predictors for variance inflation factors.')
    if method in {'paired_t','wilcoxon','kendall'}:require(len(features)==2,'Paired tests require exactly two matched columns.')
    if method=='friedman':require(len(features)>=3,'Friedman requires at least three matched columns.')
    if method in CHANGES|{'autoregression'}:require(len(features)==1,'Select exactly one measured feature for ordered analysis.')
    input_policy=feature_policy(method)
    if input_policy['mode']=='paired':require(len(features)==2,input_policy['description'])
    if input_policy['mode']=='ordered':require(len(features)==1,input_policy['description'])
    if method=='descriptive':
        return {'valid':not errors,'errors':errors,'warnings':['Each selected column uses its own valid observations.'],'valid_rows':None,'scope':scope,'feature_policy':input_policy}
    from .estimators import validate as validate_estimator
    from fastapi import HTTPException
    try:validate_estimator(request,features)
    except HTTPException as exc:errors.append(str(exc.detail))
    extras=[]
    if method in REGRESSIONS|CLASSIFIERS|{'regression','regression_compare','kaplan_meier','cox_ph'}:
        require(request.target in columns,'Select a target/duration column.')
        if method not in CLASSIFIERS:require(columns.get(request.target,{}).get('numeric',False),'Target/duration must be numeric.')
        if method!='kaplan_meier':require(request.target not in features,'Target must not also be a predictor.')
        extras.append(request.target)
    if method in GROUPED:
        require(request.group in columns and request.group not in features,'Choose a group column different from measured features.')
        if method=='ks_2samp':
            from .categorical import allowed_dtype
            require(allowed_dtype(columns.get(request.group,{}).get('dtype','')),'KS group must use scalar text, boolean or numeric values; temporal/nested/binary groups are unsupported.')
        extras.append(request.group)
    if method in CHANGES|{'autoregression','ruptures'}:
        orders=request.order_keys
        require(bool(orders) and len(set(orders))==len(orders) and all(c in columns for c in orders),'Select distinct order columns.')
        require(bool(orders) and (columns.get(orders[0],{}).get('numeric') or e.temporal(columns.get(orders[0],{}).get('dtype',''))),'Select a numeric or temporal order column.')
        require(not any(c in features for c in orders),'Order column must differ from measured features.')
        extras.extend(orders)
    if method in {'kaplan_meier','cox_ph'}:
        require(request.event_column in columns and columns.get(request.event_column,{}).get('numeric',False),'Select a numeric event column (0/1).')
        require(request.event_column!=request.target,'Duration and event columns must differ.')
        if method=='cox_ph':require(request.event_column not in features,'Event must not also be a predictor.')
        extras.append(request.event_column)
    require(not(request.execution_mode=='sample' and method in CHANGES|{'ruptures','autoregression'}),'Ordered and survival methods require whole-data execution.')
    require(not request.tuning.enabled or method in REGRESSIONS|CLASSIFIERS|{'autoregression'},'Automatic parameter search is unavailable for this method.')
    if request.execution_mode in {'auto','latest','sample'}:
        from fastapi import HTTPException
        if errors:return {'valid':False,'errors':errors,'warnings':warnings,'valid_rows':None,'scope':scope}
        effective=request.model_copy(update={'execution_mode':'exact','features':features})
        if method=='ruptures':
            from .adaptive import guard
            try:guard(request,profile['rows'])
            except HTTPException as exc:return {'valid':False,'errors':[str(exc.detail)],'warnings':warnings,'valid_rows':None,'scope':scope}
            checked=check(identifier,effective,source_override,profile_override)
            checked['scope']=scope
            return checked
        from .adaptive import prepare_sql,messages
        from fastapi import HTTPException
        try:
            with e.session() as connection:
                selected,selection=prepare_sql(connection,dataset_source(),request.model_copy(update={'features':features}),profile,scan)
            checked=check(identifier,effective,selected,{**profile,'rows':selection.selected},_frame_ols=method=='regression' and selection.strategy!='full')
            checked['scope']=scope
            checked['automatic_selection']=selection.receipt()
            if method=='ks_2samp':checked['group_counts']=selection.groups
            if selection.strategy!='full':checked['warnings'][0:0]=messages(selection,request)
            return checked
        except HTTPException as exc:return {'valid':False,'errors':[str(exc.detail)],'warnings':warnings,'valid_rows':None,'scope':scope}
    streamed={'descriptive','regression','kmeans','pca','ttest','anova'} | ({'correlation'} if request.correlation=='pearson' else set())
    require(not(request.execution_mode=='exact' and profile['rows']>100000 and method not in streamed|{'gaussian_mixture','ks_2samp'} and method!='ruptures'), 'This method requires an explicit sample above 100,000 source rows.' if scope['sampling'] else 'Whole-data execution is limited to 100,000 source rows. Prepare a smaller contiguous time window or a scientifically defined cohort; random sampling is not supported.')
    if request.execution_mode=='exact' and profile['rows']>100000 and method in {'kmeans','pca'}:
        from .estimators import validate_incremental_options
        try:validate_incremental_options(request)
        except HTTPException as exc:errors.append(str(exc.detail))
    require(not(request.persist_model and method=='dbscan' and (request.execution_mode=='sample' or profile['rows']>10000)), 'DBSCAN model storage requires whole-data execution with at most 10,000 source rows. Disable model storage to analyze an explicit sample.')
    if method=='ruptures':
        from .change_points import validate,input_rows
        from fastapi import HTTPException
        try:validate(request,input_rows(request.change_points,profile['rows']),len(features))
        except HTTPException as exc:errors.append(str(exc.detail))
    if errors:return {'valid':False,'errors':errors,'warnings':warnings,'valid_rows':None,'scope':scope}
    names=list(dict.fromkeys(features+[c for c in extras if c]))
    conditions=[f'{e.finite(c)} IS NOT NULL' if columns[c]['numeric'] else f'{e.ident(c)} IS NOT NULL' for c in names]
    source=f'({dataset_source()}) AS input';where=(' OR ' if method in {'descriptive','correlation'} else ' AND ').join(conditions)
    selected_rows=profile['rows']
    with e.session() as connection:
        if source_override is not None:connection.execute('SET threads=1')
        if method=='ruptures':
            from .change_points import ordered_source
            from fastapi import HTTPException
            try:
                window=ordered_source(connection,dataset_source(),request,columns,scan)
            except HTTPException as exc:
                return {'valid':False,'errors':[str(exc.detail)],'warnings':warnings,'valid_rows':None,'scope':scope}
            source=f'({window}) AS input'
            selected_rows=input_rows(request.change_points,profile['rows'])
            if request.change_points.overflow=='latest':warnings.append('The most recent ordered rows are analyzed; older rows outside the configured window are excluded.')
        variation=e.finite if method in {'gaussian_mixture','vif'} else e.ident
        aggregates=['count(*) AS n']+[f'CASE WHEN min({variation(c)})<>max({variation(c)}) THEN 2 WHEN count({variation(c)})>0 THEN 1 ELSE 0 END AS u{i}' for i,c in enumerate(features)]
        stats=scan(connection,f'SELECT {",".join(aggregates)} FROM {source} WHERE {where}')[0]
        n=stats['n'];effective=min(n,request.sample_size) if request.execution_mode=='sample' else n
        minimum=complete_row_minimum(method,len(features),mixture_components=request.hyperparameters.mixture_components)
        if method=='regression':
            from . import ols_terms
            configured_ols=ols_terms.configured(request.hyperparameters)
            if configured_ols:
                minimum=ols_terms.required_rows(len(features),request.hyperparameters)
        if method == 'correlation':
            import itertools, math
            pairs=list(itertools.combinations(features,2))
            expressions=[]
            for index,(left,right) in enumerate(pairs):
                a,b=e.finite(left),e.finite(right)
                expressions.extend([f'count(*) FILTER(WHERE {a} IS NOT NULL AND {b} IS NOT NULL) AS n{index}',f'corr({a},{b}) AS r{index}'])
            counts=scan(connection,f'SELECT {",".join(expressions)} FROM {source}')[0]
            usable=sum(counts[f'n{i}']>=3 and counts[f'r{i}'] is not None and math.isfinite(counts[f'r{i}']) for i in range(len(pairs)))
            require(usable>0,'At least one varying column pair with 3 finite observations is required.')
            warnings.append(f'Pairwise missing-value exclusion: {usable} of {len(pairs)} pairs can be computed; unavailable pairs remain empty.')
        else:
            require(effective>=minimum,f'At least {minimum} complete finite observations are required; {effective} are available.')
        if method not in {'descriptive','association_rules','kaplan_meier','wilcoxon','gaussian_mixture','ks_2samp','onesample_t','paired_t','ttest','anova','levene','vif'}:require(any(stats[f'u{i}']>1 for i in range(len(features))),'Selected features have no variation.')
        if method=='vif' and effective>=minimum:
            varying=sum(stats[f'u{i}']>1 for i in range(len(features)))
            if effective<=varying:
                warnings.append('The complete observations do not outnumber the varying predictors. The selected cohort can force linear dependence.')
        cap=scope['valid_limit'] or 100000
        if method not in {'descriptive','regression','kmeans','pca','ttest','anova'} and not(method=='correlation' and request.correlation=='pearson'):
            require(effective<=cap,f'This method supports at most {cap} observations. Select a smaller explicit sample when supported.')
        if method=='ruptures':require(n==selected_rows,'Change-point analysis requires complete finite measures; prepare missing values first.')
        if method=='normality' and effective>5000:warnings.append(NORMALITY_WARNING)
        if method=='kendall':require(all(stats[f'u{i}']>1 for i in range(len(features))),'Kendall tau-b requires variation in both paired columns.')
        if method in {'ecdf','qq','normality'}:require(stats['u0']>1,'The measured feature must have variation.')
        if method=='kmeans':require(request.k<effective,'Cluster count must be smaller than the valid row count.')
        if method in GROUPED|CLASSIFIERS:
            key=request.group if method in GROUPED else request.target
            if method=='kruskal':
                grouped=f'SELECT {e.ident(key)} AS label,count({e.finite(features[0])}) AS n FROM {source} WHERE {e.ident(key)} IS NOT NULL GROUP BY {e.ident(key)}'
                all_groups=scan(connection,grouped+' LIMIT 21')
                require(len(all_groups)<=20,'Kruskal–Wallis supports at most 20 input groups.')
                groups=[g for g in all_groups if g['n']>=5]
                excluded=[g for g in all_groups if g['n']<5]
                require(len(groups)>=2,'Kruskal–Wallis requires at least two groups with 5 or more valid rows after exclusions.')
                n=sum(g['n'] for g in groups)
                if excluded:
                    warnings.append('Groups excluded (fewer than 5 valid rows): '+', '.join(f"{g['label']} ({g['n']})" for g in excluded)+'. Results apply only to included groups.')
                if groups:
                    retained=f'{e.ident(key)} IN (SELECT {e.ident(key)} FROM {source} GROUP BY {e.ident(key)} HAVING count({e.finite(features[0])})>=5)'
                    variation=scan(connection,f'SELECT min({e.finite(features[0])}) AS lo,max({e.finite(features[0])}) AS hi FROM {source} WHERE {retained}')[0]
                    require(variation['lo']!=variation['hi'],'Included groups have no variation; the rank test cannot be computed.')
            if method in CLASSIFIERS:
                from .classifier_orientation import aggregate_levels,orientation
                native_key=e.ident(key)
                floating=columns[key]['dtype'].upper() in {'FLOAT','REAL','DOUBLE','FLOAT4','FLOAT8'}
                # Native numeric equality merges +/-0, whereas the legacy
                # fitted string labels distinguish them. Preserve that exact
                # model-label convention without changing fitting/cohorts.
                grouped_by=native_key+(f',signbit({native_key})' if floating else '')
                grouped=connection.execute(f'SELECT any_value({native_key}) AS label,count(*) AS n FROM {source} WHERE {where} GROUP BY {grouped_by} LIMIT 21').fetchdf()
                levels=aggregate_levels(grouped)
                groups=[{'n':level['count']} for level in levels]
                class_details={'class_levels':levels[:20],'class_count':len(levels),
                               'class_levels_truncated':len(grouped)>20,
                               'classification_positive_class':request.classification_positive_class}
                require(2<=len(groups)<=20 and len(grouped)<=20,f'Classification requires 2–20 distinguishable classes. The selected cohort contains {group_count_label(len(levels))}.')
                if groups:
                    minimum_class=min(g['n'] for g in groups)
                    require(minimum_class>=4,f'Classification requires at least 4 complete observations per class. The smallest class has {minimum_class}.')
                try:class_details.update(orientation([level['label'] for level in levels],request.classification_positive_class))
                except HTTPException as exc:errors.append(str(exc.detail))
                import math
                held_out=math.ceil(effective*request.hyperparameters.test_size)
                require(min(held_out,effective-held_out)>=len(groups),'Train and holdout partitions must each contain every class. Adjust the holdout ratio or use more rows.')
                if request.tuning.enabled:require(all(math.floor(g['n']*(1-request.hyperparameters.test_size))>=request.tuning.folds for g in groups),'Reduce CV folds or provide more training observations per class.')
            elif method!='kruskal':
                group_errors,group_warnings,group_rows=_grouped_preflight(connection,source,columns,method,key,features[0],where)
                errors.extend(group_errors);warnings.extend(group_warnings)
                if group_rows is not None:n=group_rows
        if method in REGRESSIONS|{'regression','regression_compare'}:
            count=scan(connection,f'SELECT count(DISTINCT {e.ident(request.target)}) AS n FROM {source} WHERE {where}')[0]['n']
            require(count>1,'Target must vary across valid observations.')
        if method=='regression' and not errors:
            from .streamed_ols import hash_partition,training_design
            training=f'SELECT * FROM {source} WHERE {where}'
            if not _frame_ols:
                partition=hash_partition(connection,training,features,request.target,request.hyperparameters,reader=scan)
                ols_details={'ols_partition':{'split':'deterministic_hash_holdout' if partition['holdout'] else 'resubstitution',**{key:partition[key] for key in ['complete_rows','train_rows','test_rows','training_target_varies']}}}
                require(partition['training_target_varies'],'OLS training target is constant in the recorded hash partition; change the seed/holdout fraction or cohort before Run. No split or estimator fallback is applied.')
                train_rows=partition['train_rows']
                if partition['holdout']:
                    training+=f' AND {partition["training"]}'
            else:
                import math
                train_rows=effective-math.ceil(effective*request.hyperparameters.test_size) if effective>=20 else effective
            if configured_ols:
                training_minimum=ols_terms.required_rows(len(features),request.hyperparameters,2)
                require(train_rows>=training_minimum,f'The configured OLS design requires at least {training_minimum} complete training rows; {train_rows} are available.')
            if not errors and (configured_ols or len(features)<=ols_terms.MAX_BASELINE_DESIGN_CHECK_PREDICTORS):
                try:
                    design=training_design(connection,training,features,request.target,frame_rows=effective if _frame_ols else None,
                        hyperparameters=request.hyperparameters,reader=None if _frame_ols else scan)
                except HTTPException as exc:
                    errors.append(str(exc.detail))
                else:
                    ols_details['ols_design']=design
                    if configured_ols:
                        require(design['predictors_vary'],'The configured OLS design requires at least one varying training predictor.')
                        require(design['target_varies'],'OLS training target is constant in the recorded partition. Change the seed, holdout fraction or cohort before Run.')
                    if design['rank']<design['candidate_terms']:
                        warnings.append(f"The candidate OLS training design is rank deficient ({design['rank']} of {design['candidate_terms']} predictor terms). Coefficients for dependent terms may not be uniquely identifiable.")
                    elif design['condition_number']>=ols_terms.COLLINEARITY_CONDITION:
                        warnings.append(f"The candidate OLS training design has strong collinearity (standardized condition number {design['condition_number']:.3g}). Coefficients may be unstable.")
                    if design['residual_degrees_of_freedom']<=0:
                        warnings.append('The candidate OLS training design has no residual degrees of freedom.')
        if method=='association_rules':
            binary=' OR '.join(f'{e.ident(c)} NOT IN (0,1)' for c in features)
            invalid=scan(connection,f'SELECT count(*) AS n FROM {source} WHERE ({where}) AND ({binary})')[0]['n']
            require(not invalid,'Association rules require binary 0/1 item indicators.')
        if method=='wilcoxon':
            difference=f'({e.finite(features[0])})-({e.finite(features[1])})'
            nonzero=scan(connection,f'SELECT count(*) AS n FROM {source} WHERE ({where}) AND ({difference})<>0')[0]['n']
            require(nonzero>0,'Wilcoxon requires at least one nonzero paired difference.')
        if method=='ecdf' and not(request.execution_mode=='sample' and request.sample_size<=5000):
            distinct=scan(connection,f'SELECT count(*) AS n FROM (SELECT DISTINCT {e.ident(features[0])} FROM {source} WHERE {where} LIMIT 5001)')[0]['n']
            require(distinct<=5000,'ECDF supports at most 5,000 distinct plotted values. Reduce the explicit sample size.')
        if method=='gaussian_mixture':
            constants=[c for i,c in enumerate(features) if stats[f'u{i}']<=1]
            if constants:warnings.append('Constant features provide no separation and use covariance regularization: '+', '.join(constants))
            k=request.hyperparameters.mixture_components
            values=','.join(e.finite(c) for c in features)
            distinct=scan(connection,f'SELECT count(*) AS n FROM (SELECT DISTINCT {values} FROM {source} WHERE {where} LIMIT {k})')[0]['n']
            require(distinct>=k,'Mixture component count cannot exceed distinct complete observations.')
        if method=='kmeans':
            from .sql_preprocessing import count_unique
            count=count_unique(connection,f'SELECT * FROM {source} WHERE {where}',features,reader=scan)
            processed_details={'processed_unique':count,'processed_unique_basis':'Finite Float64 complete-row anchor/range and SQL normalized mean/population-standard-deviation coordinates; full distinct-vector aggregation may scan/spill.'}
            require(request.k<=count,'Cluster count cannot exceed distinct observations after Float64 preprocessing.')
        if method=='hotelling':
            from .hotelling import reference_vector,validate as validate_hotelling
            try:
                reference_vector(features,request.null_mean_by_feature,request.null_mean)
                if not errors and n<=cap:
                    values=connection.execute(f'SELECT {",".join(e.finite(c)+" AS "+e.ident(c) for c in features)} FROM {source} WHERE {where} LIMIT {cap+1}').fetchnumpy()
                    import numpy as np
                    checked=validate_hotelling(np.column_stack([values[c] for c in features]),features,request.null_mean_by_feature,request.null_mean)
                    if checked['test_status']!='computed':warnings.append('Hotelling inference unavailable: covariance is ill-conditioned; no pseudoinverse is applied.')
            except HTTPException as exc:errors.append(str(exc.detail))
        if method=='friedman':
            varied=' OR '.join(f'{e.ident(c)}!={e.ident(features[0])}' for c in features[1:])
            count=scan(connection,f'SELECT count(*) AS n FROM {source} WHERE ({where}) AND ({varied})')[0]['n']
            require(count>0,'Matched conditions have no within-row differences.')
        if request.tuning.enabled:require(effective<=20000,'Automatic parameter search supports at most 20,000 observations.')
        if method in CHANGES|{'autoregression'}:
            orders=request.order_keys
            order=','.join(e.ident(c) for c in orders)
            complete=' AND '.join(f'{e.ident(c)} IS NOT NULL'+(f' AND isfinite({e.ident(c)})' if columns[c].get('numeric') else '') for c in orders)
            counts=scan(connection,f'SELECT count(*) AS n,count(*) FILTER(WHERE {complete}) AS present,count(DISTINCT ({order})) AS unique_n FROM {source}')[0]
            require(counts['n']==counts['present']==counts['unique_n'],'Order values must be unique and nonmissing.')
            if method=='autoregression':
                require(n==counts['n'],'Forecasting does not allow missing or nonfinite measures.')
                lags=request.hyperparameters.lags
                require(effective>=max(40,3*lags),'Autoregression requires at least max(40, 3 × lags) complete observations.')
                require(int((effective-lags)*(1-request.hyperparameters.test_size))>=max(lags+2,request.tuning.folds+2),'Too few training windows for the lag count and holdout ratio.')
                if len(orders)==1:
                    coordinate=e.coordinate(orders[0],columns[orders[0]]['dtype'])
                    gaps=scan(connection,f'SELECT min(gap) AS low,max(gap) AS high FROM (SELECT ({coordinate})-lag({coordinate}) OVER(ORDER BY {order}) AS gap FROM {source})')[0]
                    if gaps['low'] is not None:
                        require(gaps['low']>0 and abs(gaps['high']-gaps['low'])<=1e-8+abs(gaps['low'])*1e-7,'Forecasting requires equally spaced order values. Resample irregular data first.')
                else:warnings.append('Composite order forecasts observation steps, not elapsed time. Filter independent series before analysis.')
        if method in {'kaplan_meier','cox_ph'}:
            duration=e.ident(request.target);event=e.ident(request.event_column)
            invalid=scan(connection,f'SELECT count(*) FILTER(WHERE {duration}<=0 OR {event} NOT IN (0,1)) AS invalid,sum({event}) AS events FROM {source} WHERE {where}')[0]
            require(invalid['invalid']==0 and (invalid['events'] or 0)>=2,'Survival requires positive durations, binary events and at least two observed events.')
    mixture_details={}
    if method=='ks_2samp' and not errors:
        from .ks_two_sample_scope import groups_sql,public_groups
        from .adaptive import Selection
        with e.session() as connection:groups=public_groups(groups_sql(connection,dataset_source(),request.model_copy(update={'features':features}),columns))
        if request.hyperparameters.ks_p_method=='asymp' and min(group['selected_rows'] for group in groups)<=1:
            warnings.append('Asymptotic KS p-values can be nonfinite or zero for very small groups. Nonfinite values use an announced exact fallback; finite zeros remain labeled approximate.')
        mixture_details={'requested_p_method':request.hyperparameters.ks_p_method,'calculation_note':'Actual mode and any library or nonfinite-value fallback are reported after execution.','group_counts':groups,'coordinate_type':'float64','source_measurement_dtype':columns[features[0]]['dtype'],'projection_warning':'Statistics use finite Float64 measurements; finer source distinctions may merge.','automatic_selection':Selection('valid_only',profile['rows'],n,n,scope['valid_limit'],groups,columns[features[0]]['dtype']).receipt()}
    if method=='gaussian_mixture':
        from .adaptive import Selection
        mixture_details={'resource_budget':scope['resource_budget'],'automatic_selection':Selection('valid_only',profile['rows'],n,n,scope['valid_limit']).receipt()}
    return {**ols_details,**processed_details,**mixture_details,**class_details,'valid':not errors,'errors':errors,'valid_rows':n,'scope':scope,'warnings':warnings+([] if method=='ruptures' else ['Missing/nonfinite rows are excluded. Convergence, independence and representativeness still require review after fitting.'])}
