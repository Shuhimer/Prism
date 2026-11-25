"""Static classical-model handler shared by frame/SQL execution and preflight."""
import numpy as np
from fastapi import HTTPException
from .... import engine as e
from .catalog import METHODS,CLASSIFIERS,INDEPENDENT,FORECASTS
from .contracts import validate_roles,parameters,check_frame,fail
from .sampling import load_sql,profile_frame


def _frame_checks(frame,request,p,series):
    x=check_frame(frame,request,p)
    if series is not None:
        if request.method=='prophet':
            from .volatility_prophet import _dates
            from .forecast import _future
            _dates(series.native_order);_dates(_future(series.native_order,series.receipt,p['horizon'])[0])
        n=len(frame);minimum=METHODS[request.method]['minimum_rows']
        if request.method=='sarima' or request.method in {'holt_winters','ets'} and p['seasonal']!='none':minimum=max(minimum,3*p['period'])
        train=int(n*(1-p['holdout_fraction']))
        if np.ptp(frame[request.features[0]].to_numpy(dtype=float)[:train])==0:fail('The chronological training window has no variation; prepare a longer regular window.')
        if train<minimum:fail(f'The training window needs at least {minimum} regular observations before the chronological holdout; {train} are available.')
        if request.method in {'holt_winters','ets'} and (p['trend']=='mul' or p['seasonal']=='mul' or p.get('error')=='mul') and (x<=0).any():fail('Multiplicative smoothing requires strictly positive measurements.')
    return x


def _single_sql(connection,source,request,profile,preflight=False):
    spec=METHODS[request.method];p=parameters(request)
    from ..evaluation import enforce
    enforce(request)
    frame,selection,series=load_sql(connection,source,request,profile)
    _frame_checks(frame,request,p,series)
    if preflight:
        result={'valid':True,'errors':[],'warnings':['Model assumptions and representativeness require review; automatic row handling does not verify them.'],
                'valid_rows':len(frame),'source_rows':profile['rows']}
        if selection is not None:result['automatic_selection']=selection.receipt()
        if series is not None:result['series_cohort']=series.receipt
        if request.method in CLASSIFIERS:
            from ..classifier_orientation import normalize_labels,orientation
            counts=normalize_labels(frame[request.target]).value_counts()
            result.update(class_levels=[{'label':label,'count':int(counts[label])} for label in sorted(counts.index)],
                          **orientation(sorted(counts.index),request.classification_positive_class))
        return result
    result={'method':request.method,'parameters':{**request.model_dump(),'algorithm_parameters':p},'source_rows':profile['rows'],
            'used_rows':len(frame),'dropped_rows':0,'metrics':[],'tables':[],'plot':None,'notes':[],
            'applied_parameters':{'estimator':spec['label'],'parameters':p}}
    if request.method=='distribution_fit':
        from .distributions import run
    elif request.method in {'garch','prophet'}:
        from .volatility_prophet import run
    elif request.method=='poisson_regression':
        from .count_regression import run
    elif spec['family'] in {'classification','regression'}:
        from .supervised import run
    elif spec['family'] in {'clustering','embedding','anomaly','feature_selection'}:
        from .unsupervised import run
    elif spec['family'] in {'independent','grouped','mixed'}:
        from .inference import run
    elif spec['family']=='association':
        from .patterns import run
    elif spec['family']=='optimization':
        from .optimization import run
    elif spec['family']=='forecast':
        from .forecast import run
    else:raise RuntimeError('Unknown trusted estimator family')
    try:
        value=run(frame,request,p,result,series) if series is not None else run(frame,request,p,result)
    except HTTPException:raise
    except (ValueError,np.linalg.LinAlgError,OverflowError,FloatingPointError) as error:
        fail('The selected cohort or parameters cannot fit this model: '+str(error)[:500])
    for metric in value.get('metrics',[]):
        number=metric.get('value')
        if isinstance(number,(float,np.floating)) and not np.isfinite(number):
            metric.update(value=None,status='unavailable_numeric_range')
            value['notes'].append('A derived metric exceeds finite Float64 range and is unavailable; rescale inputs consistently.')
    if selection is not None:
        from ..adaptive import annotate
        value=annotate(value,selection,request,frame)
    else:
        value['series_cohort']=series.receipt
        value['automatic_selection']={'strategy':'latest' if series.receipt['scope_applied']=='latest' else 'full',
            'effective_mode':'latest' if series.receipt['scope_applied']=='latest' else 'exact','population_rows':profile['rows'],
            'eligible_rows':profile['rows'],'selected_rows':len(frame),'limit':spec['max_rows'],'excluded_invalid_rows':0,
            'unselected_eligible_rows':profile['rows']-len(frame),'seed':None}
        value['sampled']=False;value['sample_rows']=None
    return value


def run_sql(connection,source,request,profile):
    validate_roles(request,{column['name']:column for column in profile['columns']})
    if request.method=='mutual_information' and request.algorithm_parameters.get('predictor_scope')=='all_numeric':
        from .mutual_information import run
        return run(connection,source,request,profile,parameters(request))
    if request.method in INDEPENDENT and len(request.features)>1:
        from ..column_batches import run_columns
        result=run_columns(request,lambda child:_single_sql(connection,source,child,profile))
        if request.method=='bayesian_mean':result['notes'].append('Posterior intervals are pointwise Bayesian credible intervals under the declared normal–inverse-gamma prior, not simultaneous confidence intervals or p-values.')
        return result
    return _single_sql(connection,source,request,profile)


def run_frame(frame,request):
    with e.session() as connection:
        profile=profile_frame(frame,connection)
        return run_sql(connection,'SELECT * FROM additional_analysis_input',request,profile)


def preflight(connection,source,request,profile):
    try:
        validate_roles(request,{column['name']:column for column in profile['columns']})
        if request.method=='mutual_information' and request.algorithm_parameters.get('predictor_scope')=='all_numeric':
            from .mutual_information import preflight as check
            return check(connection,source,request,profile,parameters(request))
        if request.method in INDEPENDENT and len(request.features)>1:
            checks=[{'column':name,**preflight(connection,source,request.model_copy(update={'features':[name]}),profile)} for name in request.features]
            errors=[item['column']+': '+'; '.join(item['errors']) for item in checks if not item['valid']]
            valid=any(item['valid'] for item in checks)
            warnings=list(dict.fromkeys(warning for item in checks if item['valid'] for warning in item['warnings']))
            return {'valid':valid,'errors':[] if valid else errors,'warnings':warnings+errors if valid else [],'valid_rows':None,'column_checks':checks}
        return _single_sql(connection,source,request,profile,preflight=True)
    except HTTPException as error:
        if error.status_code!=422:raise
        return {'valid':False,'errors':[str(error.detail)],'warnings':[],'valid_rows':None}
