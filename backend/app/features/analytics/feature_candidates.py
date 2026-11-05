"""Explainable, method-aware screening; not predictive feature importance or causal selection."""
import math
import re
from ... import storage, engine as e
from .preflight import scan, CLASSIFIERS, MINING, GROUPED
from ...advanced_analysis import REGRESSIONS, CHANGES

SUPERVISED = REGRESSIONS | CLASSIFIERS | {'regression','regression_compare','cox_ph'}


def limits(method):
    from .feature_policy import feature_policy
    policy=feature_policy(method)
    return policy['minimum'],policy['maximum']


def required_roles(request):
    roles=[]
    if request.method in SUPERVISED|{'kaplan_meier'}:roles.append(request.target)
    if request.method in GROUPED:roles.append(request.group)
    if request.method in CHANGES|{'autoregression'}:roles.append(request.order_column)
    if request.method in {'kaplan_meier','cox_ph'}:roles.append(request.event_column)
    return roles


def rank(columns, stats, rows, request):
    method=request.method; minimum, maximum=limits(method)
    if maximum is None:maximum=len(columns)
    if method=='kaplan_meier':minimum,maximum=1,1
    roles=set(required_roles(request))
    if method=='kaplan_meier':roles.discard(request.target)
    min_rows=30 if method in CLASSIFIERS else 20 if method in REGRESSIONS else 10 if method in CHANGES|{'friedman'} else 5 if method in MINING|SUPERVISED|{'kaplan_meier'} else 0 if method=='descriptive' else 1 if method=='association_rules' else 3
    if method=='kmeans':min_rows=max(min_rows,request.k+1)
    candidates=[]
    for column in columns:
        name=column['name']; metric=stats.get(name,{})
        count=metric.get('count',max(0,rows-column.get('missing',rows))); joint=metric.get('joint_count',count)
        unique=metric.get('unique_count',column.get('unique',0)); std=metric.get('std'); low=metric.get('min'); high=metric.get('max')
        reasons=[]; excluded=[]
        if not column['numeric'] and method!='descriptive':excluded.append('numeric_required')
        elif name in roles:excluded.append('role_column')
        elif method=='kaplan_meier' and name!=request.target:excluded.append('duration_only')
        else:
            if joint<min_rows:excluded.append('insufficient_valid_values')
            if request.execution_mode=='sample' and request.sample_size<min_rows:excluded.append('sample_too_small')
            constant=(low is None or low==high) if column['numeric'] else unique<=1
            if constant and method!='descriptive':excluded.append('no_variation')
            if method=='association_rules' and (metric.get('non_binary',0)>0 or constant):excluded.append('binary_required')
            if method=='association_rules' and metric.get('mean',0) is not None and metric.get('mean',0)<request.hyperparameters.min_support:excluded.append('insufficient_support')
            if constant:reasons.append('constant')
        coverage=joint/rows if rows else 0
        spread=0.0
        if std is not None and low is not None and high is not None and high>low:
            scale=max(abs(low),abs(high),1e-300)
            spread=min(1.0,(std/scale)/((high/scale)-(low/scale)))
        # Spread is dimensionless: changing currency/measurement units cannot raise rank.
        score=80*coverage+15*spread+5*min(1,unique/max(2,min(count,20)))
        if coverage<.9:reasons.append('missing_values')
        if spread>0:reasons.append('usable_spread')
        # Unique continuous measurements are not IDs merely because all values differ.
        id_like=bool(re.search(r'(^|_)(id|index|seq|key)($|_)',name,re.I)) and unique>=count*.9 and count>0
        if id_like and method!='descriptive':score-=50;reasons.append('identifier_like')
        if metric.get('non_binary')==0 and count:reasons.append('binary_values')
        candidates.append({'column':name,'dtype':column['dtype'],'eligible':not excluded,'score':round(score,4),
            'reasons':excluded+reasons,'count':count,'joint_count':joint,'unique_count':unique,'unique_approximate':metric.get('unique_approximate',False) if column['numeric'] else column.get('unique_approximate',False),
            'mean':metric.get('mean'),'std':std,'min':low,'max':high,'coverage':round(coverage,6)})
    candidates.sort(key=lambda item:(not item['eligible'],-item['score'],item['column']))
    eligible=[item for item in candidates if item['eligible']]
    # Respect multivariate complete-case degrees of freedom conservatively per column;
    # actual intersections/covariance still belong to preflight, not marginal metadata.
    if method in SUPERVISED|MINING|{'hotelling'} and eligible:
        maximum=min(maximum,max(0,min(min(item['joint_count'],request.sample_size) if request.execution_mode=='sample' else item['joint_count'] for item in eligible[:maximum])-3))
    selected=[item['column'] for item in eligible[:maximum]]
    warnings=['Metadata screening does not prove joint completeness, independence, full rank or predictive value. Run preflight before analysis.']
    if len(selected)<minimum:warnings.append('Too few suitable columns for this method. Review the excluded columns and analysis settings.')
    if len(eligible)>maximum:warnings.append('Eligible columns exceed the method limit; the highest-ranked candidates were selected.')
    return {'method':method,'selected':selected,'candidates':candidates,'rows':rows,'minimum_features':minimum,'maximum_features':maximum,'warnings':warnings,
        'basis':'Full-dataset finite-value aggregates; distinct counts are approximate above 100,000 rows. Coverage, scale-free spread and cardinality determine rank; likely identifiers are penalized. No target association is used.'}


@storage.pinned_entry
def recommend(identifier, request):
    profile=storage.get(identifier); columns=profile['columns']; by_name={c['name']:c for c in columns}; stats={}
    roles=required_roles(request)
    role_condition=' AND '.join(f'{e.finite(name) if by_name[name]["numeric"] else e.ident(name)} IS NOT NULL' for name in roles if name in by_name) or 'TRUE'
    numeric=[c for c in columns if c['numeric']]
    source=e.source(identifier)
    # Bounded expression batches; raw rows are never materialized in Python/browser.
    with e.session() as connection:
        for offset in range(0,len(numeric),48):
            batch=numeric[offset:offset+48]; expressions=['count(*) AS total']
            for i,column in enumerate(batch):
                value=e.finite(column['name'])
                for key,expr in {'count':f'count({value})','joint_count':f'count({value}) FILTER (WHERE {role_condition})',
                    'unique_count':f'approx_count_distinct({value})' if profile['rows']>100000 else f'count(DISTINCT {value})','mean':f'avg({value})','std':f'stddev_samp({value})',
                    'min':f'min({value})','max':f'max({value})','non_binary':f'count(*) FILTER (WHERE {value} NOT IN (0,1))'}.items():
                    expressions.append(f'{expr} AS {key}_{i}')
            result=scan(connection,f'SELECT {",".join(expressions)} FROM ({source}) AS candidates')[0]
            for i,column in enumerate(batch):
                stats[column['name']]={key:None if isinstance(value,float) and not math.isfinite(value) else value for key,value in ((key.rsplit('_',1)[0],value) for key,value in result.items() if key.endswith(f'_{i}'))}
    for values in stats.values():values['unique_approximate']=profile['rows']>100000
    result=rank(columns,stats,profile['rows'],request)
    if any(name not in by_name for name in roles):result['warnings'].append('Choose the target, group, order or event column to assess role-specific valid counts.')
    return result
