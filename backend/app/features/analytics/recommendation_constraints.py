"""Necessary model-setting constraints for metadata screening, not fitted importance."""
import math
import re


COUNT_TARGET = 'Requires non-negative integer counts with at least one positive value.'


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
