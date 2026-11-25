"""Necessary model-setting constraints for metadata screening, not fitted importance."""
import math
import re


COUNT_TARGET = 'Requires non-negative integer counts with at least one positive value.'
INTERACTION_COUNT_WARNING = 'The complete training cohort limits the number of two-way interaction predictors.'


def regression_interactions(request):
    return request.method=='regression' and request.hyperparameters.regression_interactions


def _frame_training_rows(complete, test_size):
    return complete-math.ceil(complete*test_size) if complete>=20 else complete


def interaction_capacity(eligible, maximum, request):
    """Bound feasible interaction width using marginal complete-row upper bounds."""
    from .ols_terms import required_rows

    h=request.hyperparameters
    for width in range(min(maximum,len(eligible)),1,-1):
        complete=min(item['joint_count'] for item in eligible[:width])
        if request.execution_mode=='sample':
            complete=min(complete,request.sample_size)
            # An unknown actual count just below 20 could use resubstitution.
            complete=max(min(complete,19),_frame_training_rows(complete,h.test_size))
        if complete>=required_rows(width,h):return width
    return 0


def refine_regression_interactions(identifier, request, profile, result, reader):
    """Check complete-case counts and native hash holdouts in one source scan."""
    if not regression_interactions(request) or not result['selected']:
        return result
    from ... import engine as e
    from .ols_terms import required_rows
    from .streamed_ols import hash_conditions, hash_holdout

    h=request.hyperparameters
    names=result['selected']
    target_present=any(column['name']==request.target and column['numeric'] for column in profile['columns'])
    sampled=request.execution_mode=='sample'
    native=target_present and not sampled
    source=e.source(identifier)
    columns=[*names,request.target] if target_present else names
    aliases=[f'ols_value_{i}' for i in range(len(columns))]
    projected=','.join(f'{e.finite(name)} AS {alias}' for name,alias in zip(columns,aliases))
    aggregates=[]
    for width in range(2,len(names)+1):
        values=aliases[:width]+([aliases[-1]] if target_present else [])
        valid=' AND '.join(f'{value} IS NOT NULL' for value in values)
        aggregates.append(f'count(*) FILTER (WHERE {valid}) AS n{width}')
        if native:
            training,_=hash_conditions(values,h)
            aggregates.append(f'count(*) FILTER (WHERE {valid} AND {training}) AS train{width}')
    with e.session() as connection:
        counts=reader(connection,f'SELECT {",".join(aggregates)} FROM (SELECT {projected} FROM ({source}))')[0]
    maximum=0
    for width in range(len(names),1,-1):
        complete=counts[f'n{width}']
        training=complete
        if native:
            hashed_train=counts[f'train{width}']
            if hash_holdout(complete,hashed_train,complete-hashed_train,width):training=hashed_train
        if sampled:training=_frame_training_rows(min(complete,request.sample_size),h.test_size)
        if training>=required_rows(width,h):
            maximum=width
            break
    if maximum<len(names):
        result.update(selected=names[:maximum],maximum_features=maximum)
        result['warnings'].append(INTERACTION_COUNT_WARNING)
    return result


def count_target_domain(dtype, metric):
    """Prove count-domain facts from existing extrema/schema; never scan rows.

    Integer endpoints of a floating column say nothing about its interior values.
    Native integer types, exact 0/1 profiles and constant floating values can
    establish an integral domain. Unknown evidence remains selectable.
    """
    low, high = metric.get('min'), metric.get('max')
    finite = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    bounds = [value for value in (low, high) if finite(value)]
    if any(value < 0 or value != math.floor(value) for value in bounds):
        return 'unavailable'
    native = str(dtype).strip().upper()
    integral = bool(re.fullmatch(r'(?:U?INT(?:8|16|32|64|128)?|U?(?:TINYINT|SMALLINT|INTEGER|BIGINT|HUGEINT))', native)
                    or re.fullmatch(r'(?:DECIMAL|NUMERIC|NUMBER)\(\s*\d+\s*,\s*0\s*\)', native))
    floating = native.startswith(('FLOAT', 'DOUBLE', 'REAL'))
    if finite(high) and high == 0 and finite(low) and low == 0 and (integral or floating):
        return 'unavailable'
    if not (finite(low) and finite(high) and high > 0):
        return 'unknown'
    if integral or floating and (low == high or metric.get('non_binary') == 0):
        return 'eligible'
    return 'unknown'


def additional_limits(request):
    from .additional.catalog import get_spec
    from .additional.contracts import parameters
    spec=get_spec(request.method)
    if spec is None:return None
    p=parameters(request);minimum=spec['minimum_rows'];features=spec['minimum_features']
    family=spec['family'];method=request.method
    if family=='clustering':minimum=max(minimum,p['clusters']+1)
    if method in {'umap','spectral_clustering','mutual_information'}:minimum=max(minimum,p['neighbors']+1)
    if method=='tsne':minimum=max(minimum,math.floor(p['perplexity'])+1)
    if family=='embedding' and p.get('components',0):
        minimum=max(minimum,p['components']+1);features=max(features,p['components'])
    if method in {'knn_regression','knn_classification'}:
        minimum=max(minimum,math.ceil(p['neighbors']/(1-p['test_size'])))
        while minimum-math.ceil(minimum*p['test_size'])<p['neighbors']:minimum+=1
    if family=='forecast':
        train=spec['minimum_rows']
        if method=='sarima' or method in {'holt_winters','ets'} and p['seasonal']!='none':train=max(train,3*p['period'])
        minimum=max(minimum,math.ceil(train/(1-p['holdout_fraction'])))
        while int(minimum*(1-p['holdout_fraction']))<train:minimum+=1
    return {'minimum_rows':minimum,'minimum_features':features,'parameters':p,'spec':spec}


def capacity(eligible,maximum,request,limits):
    """Bound only demonstrably impossible sizes; unknown intersections need preflight."""
    if not limits or not eligible:return maximum
    p=limits['parameters'];spec=limits['spec'];family=spec['family']
    if request.method=='poisson_regression':
        maximum=min(maximum,len(eligible))
        while maximum:
            n=min(min(item['joint_count'],spec['max_rows']) for item in eligible[:maximum])
            if request.execution_mode=='sample':n=min(n,request.sample_size)
            # An intercept plus the requested predictors needs residual degrees
            # of freedom in the training split. Rank remains a preflight check.
            if n-math.ceil(n*p['test_size'])>maximum+1:break
            maximum-=1
    if request.method=='polynomial_regression':
        maximum=min(maximum,len(eligible))
        while maximum:
            n=min(item['joint_count'] for item in eligible[:maximum])
            if request.execution_mode=='sample':n=min(n,request.sample_size)
            train=n-math.ceil(n*p['test_size'])
            terms=sum(math.comb(maximum,k) for k in range(1,min(maximum,p['degree'])+1)) if p['interaction_only'] else math.comb(maximum+p['degree'],p['degree'])-1
            if train>=terms+2:break
            maximum-=1
    if family=='clustering' and eligible:
        chosen=eligible[:maximum]
        # Product of exact marginal cardinalities is an upper bound on distinct
        # row vectors. In 1D this is exact; do not reject useful binary axes in 2D.
        if chosen and all(not item['unique_approximate'] for item in chosen):
            upper=math.prod(item['unique_count'] for item in chosen)
            if upper<p['clusters']:return 0
    return maximum
