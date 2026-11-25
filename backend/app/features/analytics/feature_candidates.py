"""Explainable, method-aware screening; not predictive feature importance or causal selection."""
import math
import re
from ... import storage, engine as e
from .preflight import scan, CLASSIFIERS, MINING, GROUPED
from ...advanced_analysis import REGRESSIONS, CHANGES

SUPERVISED = REGRESSIONS | CLASSIFIERS | {'regression','regression_compare','cox_ph'}
CATEGORICAL_SINGLE = frozenset({'binomial_test', 'chi_square_gof'})
CATEGORICAL_FEATURES = CATEGORICAL_SINGLE | {'chi_square', 'mcnemar', 'fisher_exact'}


def limits(method):
    from .feature_policy import feature_policy
    policy=feature_policy(method)
    return policy['minimum'],policy['maximum']


def required_roles(request):
    from .additional.catalog import get_spec
    if get_spec(request.method):
        from .additional.contracts import role_columns
        return role_columns(request)
    roles=[]
    if request.method in SUPERVISED|{'kaplan_meier'}:roles.append(request.target)
    if request.method in GROUPED:roles.append(request.group)
    if request.method=='seasonal_decompose':roles.append(request.order_column)
    if request.method in CHANGES|{'autoregression','ruptures'}:roles.extend(request.order_keys)
    if request.method in {'kaplan_meier','cox_ph'}:roles.append(request.event_column)
    return roles


def _roles_complete(roles, columns, stats, rows):
    """Reuse marginal counts only when every role accepts every source row.

    Numeric roles use finite counts: a non-null infinity must still force a
    joint query. Missing/legacy metadata is never evidence of completeness.
    """
    return all(
        stats.get(name, {}).get('count') == rows if columns[name]['numeric']
        else columns[name].get('missing') == 0
        for name in roles
    )


def _unavailable_roles(columns, stats, rows, request):
    """Share picker rejection evidence without scanning or inferring joint facts.

    Unassigned roles still allow exploratory feature ranking. A present role
    proven incompatible cannot support any of the recommended predictors.
    """
    from .availability import MISSING, OVERLAP, _column_status, _rules
    contract, requirement = _rules()[request.method]
    by_name = {column['name']: column for column in columns}
    issues = []
    roles=list(contract['required_roles'])
    from .additional.catalog import get_spec
    if (get_spec(request.method) or {}).get('family') == 'optimization' and request.group:
        roles.append('group')
    used=set()
    for role in roles:
        name = request.order_keys[0] if role == 'order_column' and request.order_keys else getattr(request, role, '')
        if not name:
            continue
        if name not in by_name:
            issues.append(f'{role}: {MISSING}')
            continue
        if name in used:
            issues.append(f'{role}: {OVERLAP}')
        used.add(name)
        metric = stats.get(name, {})
        summary = {**metric, 'unique_finite': metric.get('unique_count')}
        status = _column_status(request.method, role, by_name[name], summary,
                                rows, contract, requirement, request)
        if status['status'] == 'unavailable':
            issues.extend(f'{role}: {reason}' for reason in status['reasons'])
    return list(dict.fromkeys(issues))


def rank(columns, stats, rows, request):
    method=request.method; minimum, maximum=limits(method)
    if maximum is None:maximum=len(columns)
    if method=='pca':
        minimum=max(minimum,request.hyperparameters.pca_components)
    if method=='pls_regression' and request.hyperparameters.components is not None:
        minimum=max(minimum,request.hyperparameters.components)
    roles=set(required_roles(request))
    min_rows=30 if method in CLASSIFIERS else 20 if method in REGRESSIONS else 10 if method in CHANGES|{'friedman'} else 5 if method in MINING|SUPERVISED|{'kaplan_meier'} else 0 if method=='descriptive' else 1 if method in {'association_rules','ecdf','qq'} else 3
    if method=='ruptures':min_rows=2*request.change_points.min_size
    if method=='seasonal_decompose':min_rows=2*request.hyperparameters.seasonal_period
    if method in {'onesample_t','paired_t','ttest','welch_anova','vif'}:min_rows=2
    if method=='ks_2samp':min_rows=1
    if method=='hdbscan':
        from .density_hierarchy_policy import effective_min_samples
        min_rows=max(2,effective_min_samples(request))
    if method=='bootstrap_mean_ci':min_rows=2
    if method=='agglomerative_clustering':min_rows=max(2,request.hyperparameters.agglomerative_clusters)
    if method=='gaussian_mixture':min_rows=max(2,request.hyperparameters.mixture_components)
    if method=='fisher_exact':min_rows=2
    if method=='mcnemar':min_rows=1
    if method in CATEGORICAL_SINGLE | {'sign_test'}:min_rows=1
    if method=='kmeans':min_rows=max(min_rows,request.k+1)
    from .additional.catalog import get_spec
    spec=get_spec(method)
    from .recommendation_constraints import additional_limits,capacity,count_target_domain,COUNT_TARGET,interaction_capacity,regression_interactions
    interactions=regression_interactions(request)
    if interactions:
        from .ols_terms import MAX_INTERACTION_PREDICTORS
        minimum=2;maximum=min(maximum,MAX_INTERACTION_PREDICTORS)
    dynamic=additional_limits(request)
    if dynamic:
        min_rows=dynamic['minimum_rows'];minimum=max(minimum,dynamic['minimum_features'])
    from .sample_requirements import minimum_source_rows
    # A marginal valid count below the executable total-cohort floor can never
    # become sufficient by assigning roles. Preserve stronger setting-specific
    # screens and recommendation heuristics (including Welch's summary ranking).
    min_rows=max(min_rows,minimum_source_rows(method))
    target_column=next((column for column in columns if column['name']==request.target),None)
    count_target=count_target_domain(target_column['dtype'],stats.get(request.target,{})) if method=='poisson_regression' and target_column and target_column['numeric'] else None
    role_issues=_unavailable_roles(columns,stats,rows,request)
    candidates=[]
    for column in columns:
        name=column['name']; metric=stats.get(name,{})
        count=metric.get('count',max(0,rows-column.get('missing',rows))); joint=metric.get('joint_count',count)
        unique=column.get('unique',0) if method in CATEGORICAL_FEATURES else metric.get('unique_count',column.get('unique',0)); std=metric.get('std'); low=metric.get('min'); high=metric.get('max')
        reasons=[]; excluded=[]
        if method in CATEGORICAL_FEATURES:
            from .categorical import allowed_dtype
            if not allowed_dtype(column['dtype']):excluded.append('scalar_category_required')
        if not column['numeric'] and method not in CATEGORICAL_FEATURES | {'descriptive'}:excluded.append('numeric_required')
        elif name in roles:excluded.append('role_column')
        elif method=='kaplan_meier' and name!=request.target:excluded.append('duration_only')
        else:
            available=min(joint,dynamic['parameters']['window_rows'],spec['max_rows']) if dynamic and spec['family']=='forecast' else joint
            if available<min_rows:excluded.append('configured_window_too_small' if dynamic and spec['family']=='forecast' and joint>=min_rows else 'insufficient_valid_values')
            if method=='ruptures' and request.change_points.overflow=='error' and joint<rows:excluded.append('complete_ordered_values_required')
            if request.execution_mode=='sample' and request.sample_size<min_rows:excluded.append('sample_too_small')
            constant=(low is None or low==high) if column['numeric'] and method not in CATEGORICAL_FEATURES else unique<=1
            if method in {'chi_square','mcnemar','fisher_exact'} and unique>(2 if method in {'mcnemar','fisher_exact'} else 20):excluded.append('category_limit')
            if method in CATEGORICAL_SINGLE and column.get('unique_approximate') is False and unique>(2 if method=='binomial_test' else 20):excluded.append('category_limit')
            if constant and method not in CATEGORICAL_SINGLE | {'sign_test','descriptive','ecdf','qq','wilcoxon','mcnemar','gaussian_mixture','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering','bootstrap_mean_ci','hdbscan','onesample_t','paired_t','ttest','anova','vif'}:excluded.append('no_variation')
            if method=='sign_test' and low is not None and low==high==request.null_median:
                native=str(column['dtype']).upper()
                exact_coordinate=native.startswith(('FLOAT','DOUBLE','REAL')) or 'INT' in native and abs(low)<2**53
                if exact_coordinate and column.get('unique',1)<=1:excluded.append('all_values_equal_reference')
            if count_target=='unavailable':excluded.append('count_target_required')
            if role_issues:excluded.append('required_role_unavailable')
            if method=='association_rules' and (metric.get('non_binary',0)>0 or constant):excluded.append('binary_required')
            if method=='association_rules' and metric.get('mean',0) is not None and metric.get('mean',0)<request.hyperparameters.min_support:excluded.append('insufficient_support')
            if spec and spec.get('nonnegative') and low is not None and low<0:excluded.append('nonnegative_required')
            if method in {'fpgrowth','eclat'} and (metric.get('non_binary',0)>0 or low not in (0,1) or high not in (0,1)):excluded.append('binary_required')
            if spec and spec['family']=='optimization':excluded=[reason for reason in excluded if reason!='no_variation']
            if method=='distribution_fit' and request.algorithm_parameters.get('distribution','normal')!='normal' and (low is None or low<=0):excluded.append('positive_values_required')
            if method=='bayesian_mean':excluded=[reason for reason in excluded if reason!='no_variation']
            if constant:reasons.append('constant')
        coverage=joint/rows if rows else 0
        spread=0.0
        if std is not None and low is not None and high is not None and high>low:
            scale=max(abs(low),abs(high),1e-300)
            spread=min(1.0,(std/scale)/((high/scale)-(low/scale)))
        # Spread is dimensionless: changing currency/measurement units cannot raise rank.
        score=80*coverage+15*spread+5*min(1,unique/max(2,min(count,20)))
        if method in CATEGORICAL_FEATURES:
            score=95*coverage+5*min(1,unique/(2 if method in {'mcnemar','fisher_exact','binomial_test'} else 20))
            spread=0.0
        if coverage<.9:reasons.append('missing_values')
        if spread>0:reasons.append('usable_spread')
        # Unique continuous measurements are not IDs merely because all values differ.
        id_like=bool(re.search(r'(^|_)(id|index|seq|key)($|_)',name,re.I)) and unique>=count*.9 and count>0
        if id_like and method!='descriptive':score-=50;reasons.append('identifier_like')
        if metric.get('non_binary')==0 and count:reasons.append('binary_values')
        candidates.append({'column':name,'dtype':column['dtype'],'eligible':not excluded,'score':round(score,4),
            'reasons':excluded+reasons,'count':count,'joint_count':joint,'unique_count':unique,'unique_approximate':column.get('unique_approximate',True) if method in CATEGORICAL_SINGLE else metric.get('unique_approximate',False) if column['numeric'] else column.get('unique_approximate',False),
            'mean':metric.get('mean'),'std':std,'min':low,'max':high,'coverage':round(coverage,6)})
    candidates.sort(key=lambda item:(not item['eligible'],-item['score'],item['column']))
    eligible=[item for item in candidates if item['eligible']]
    # Respect multivariate complete-case degrees of freedom conservatively per column;
    # actual intersections/covariance still belong to preflight, not marginal metadata.
    if interactions:
        maximum=interaction_capacity(eligible,maximum,request)
    elif method in SUPERVISED|MINING|{'hotelling'} and eligible:
        headroom=4 if method=='regression_compare' else 3
        complete=min(item['joint_count'] for item in eligible[:maximum])
        if request.execution_mode=='sample':complete=min(complete,request.sample_size)
        maximum=min(maximum,max(0,complete-headroom))
    maximum=capacity(eligible,maximum,request,dynamic)
    selected=[item['column'] for item in eligible[:maximum]]
    if len(selected)<minimum:selected=[]
    warnings=['Metadata screening does not prove joint completeness, independence, full rank or predictive value. Run preflight before analysis.']
    warnings.extend(role_issues)
    if count_target=='unavailable':warnings.append(COUNT_TARGET)
    elif count_target=='unknown':warnings.append('Stored metadata cannot establish an integer count target; preflight checks every selected outcome.')
    if dynamic and spec['family']=='clustering' and eligible and maximum==0:
        warnings.append('The requested cluster count exceeds the maximum distinct row combinations of these candidates. Reduce clusters or supply more varied features.')
    if len(selected)<minimum:warnings.append('Too few suitable columns for this method. Review the excluded columns and analysis settings.')
    if len(eligible)>maximum:warnings.append('Eligible columns exceed the method limit; the highest-ranked candidates were selected.')
    return {'method':method,'selected':selected,'candidates':candidates,'rows':rows,'minimum_features':minimum,'maximum_features':maximum,'minimum_valid_rows':min_rows,'configured_window_rows':dynamic['parameters'].get('window_rows') if dynamic else None,'warnings':warnings,
        'basis':'Full-dataset finite-value aggregates; distinct counts are approximate above 100,000 rows. Coverage, scale-free spread and cardinality determine rank; likely identifiers are penalized. No target association is used.'}


@storage.pinned_entry
@storage.metadata_entry
def recommend(identifier, request):
    from ..datasets.statistics import ensure, candidate_stats
    profile=ensure(identifier); columns=profile['columns']; by_name={c['name']:c for c in columns}
    stats=candidate_stats(profile)
    roles=required_roles(request)
    valid_roles=[name for name in roles if name in by_name]
    # Complete target/group/order roles cannot alter a candidate's finite count.
    # Otherwise exact intersections remain necessary; marginal counts alone do
    # not establish joint completeness when either column has missing values.
    if valid_roles and not _roles_complete(valid_roles, by_name, stats, profile['rows']):
        role_condition=' AND '.join(f'{e.finite(name) if by_name[name]["numeric"] else e.ident(name)} IS NOT NULL' for name in valid_roles)
        numeric=[c for c in columns if c['numeric']]
        source=e.source(identifier)
        with e.session() as connection:
            for offset in range(0,len(numeric),48):
                batch=numeric[offset:offset+48]
                expressions=[f'count({e.finite(column["name"])}) FILTER (WHERE {role_condition}) AS n{i}' for i,column in enumerate(batch)]
                result=scan(connection,f'SELECT {",".join(expressions)} FROM ({source}) AS candidates')[0]
                for i,column in enumerate(batch):stats[column['name']]['joint_count']=result[f'n{i}']
    result=rank(columns,stats,profile['rows'],request)
    from .recommendation_groups import refine as grouped_refine
    result=grouped_refine(identifier,request,profile,result)
    from .recommendation_constraints import refine_regression_interactions
    result=refine_regression_interactions(identifier,request,profile,result,scan)
    from .recommendation_joint import refine
    result=refine(identifier,request,profile,result)
    from .recommendation_categories import refine as category_refine
    result=category_refine(identifier,request,profile,result)
    from .recommendation_optimization import refine as optimization_refine
    result=optimization_refine(request,profile['rows'],result)
    if request.method=='ruptures' and request.change_points.overflow=='latest':result['warnings'].append('Full-dataset metadata may not represent the latest window; preflight checks the selected ordered rows.')
    if request.method in {'chi_square','mcnemar','fisher_exact'}:
        result['basis']='Marginal persisted coverage and category counts only; no numeric spread or association ranking. Preflight verifies pairwise completeness and method-specific exact category counts.'
        result['warnings'].append('Category cardinality metadata can be approximate; preflight checks the full contingency table.')
    if request.method in CATEGORICAL_SINGLE:
        result['basis']='Marginal persisted coverage and native category counts only; one categorical column is selected. Preflight checks its exact observed states and configured reference probabilities.'
        result['warnings'].append('Approximate or missing category cardinality does not exclude a column. One observed state is allowed; no paired-column requirement applies.')
        if request.method=='binomial_test':result['warnings'].append('Select the positive category explicitly; recommendation never infers a successful outcome.')
        declared = request.positive_category if request.method=='binomial_test' else request.gof_expected
        if declared and len(request.features)==1:
            # A success definition/null distribution belongs to the selected
            # variable. Metadata rank cannot authorize a different hypothesis.
            retained=request.features[0]
            eligible=any(item['column']==retained and item['eligible'] for item in result['candidates'])
            result['selected']=[retained] if eligible else []
            result['hypothesis_column_preserved']=eligible
            result['warnings'].append('The configured success state or null distribution belongs to the selected column. Keep that column and validate it; choose another column and define its hypothesis explicitly to change the question.')
            if not eligible:result['warnings'].append('The column bound to this hypothesis is unavailable; no substitute column was selected.')
    if request.method=='mcnemar':
        result['warnings'].append('The ordered pair must describe the same matched observations with shared coding. Positive state is never inferred by recommendation; select a preflight category token.')
    result['statistics_source']='persisted_dataset_version'
    result['statistics_version']=profile['statistics_version']
    result['physical_version_id']=storage.resolve_identifier(identifier)
    if any(name not in by_name for name in roles):result['warnings'].append('Choose the target, group, order or event column to assess role-specific valid counts.')
    return result
