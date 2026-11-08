"""Ordinary IID empirical mean intervals, with bounded replacement draws."""
from decimal import Decimal, localcontext
import math
import numpy as np
from fastapi import HTTPException


def _cohort(frame,request,features):
    from .bootstrap_policy import validate,budget
    validate(request,features)
    if len(features)!=1:
        raise HTTPException(422,'Bootstrap child execution requires one measurement; use independent column batching.')
    try:
        raw=frame[features[0]].to_numpy(dtype=np.float64,na_value=np.nan)
    except (ValueError,TypeError,OverflowError) as exc:
        raise HTTPException(422,'Mean bootstrap requires finite Float64 measurement coordinates; rescale units.') from exc
    values=raw[np.isfinite(raw)]
    resource=budget(request,features)
    if len(values)<2:raise HTTPException(422,'Mean bootstrap intervals require at least two finite observations.')
    if len(values)>resource['row_budget']:
        raise HTTPException(422,'Selected cohort exceeds the joint requested-family bootstrap budget; use automatic/sample execution or reduce resamples/features.')
    return values,{'feature':features[0],'source_rows':len(raw),'eligible_rows':len(values),'selected_rows':len(values),
        'excluded_invalid_rows':len(raw)-len(values),'constant':bool(np.all(values==values[0])),
        'observation_unit':getattr(request,'observation_unit','unknown'),
        'assumption_status':'unverified_assumptions' if getattr(request,'observation_unit','unknown')=='unknown' else 'declared_independent',
        'resource_budget':resource}


def validate_cohort(frame,request,features):
    """No draw allocation or inference; only selected-cohort eligibility."""
    return _cohort(frame,request,features)[1]


def _display(value):
    # Decimal text retains extended accumulator values beyond Float64 bounds.
    decimal_value=Decimal(str(value))
    number=float(decimal_value)
    status='overflow' if not math.isfinite(number) else 'underflow' if number==0 and decimal_value!=0 else 'finite'
    return (number if status=='finite' else None),status,str(decimal_value)


from .stable_means import mean_rows as _mean_rows


def _quantiles(means,probabilities):
    if means.dtype!=object:
        return np.quantile(means,probabilities,method='linear')
    ordered=sorted(means)
    output=[]
    with localcontext() as context:
        context.prec=80
        for probability in probabilities:
            position=Decimal.from_float(float(probability))*(len(ordered)-1)
            index=int(position)
            fraction=position-index
            output.append(ordered[index]+fraction*(ordered[min(index+1,len(ordered)-1)]-ordered[index]))
    return output


def run(frame,request,features,result):
    from .bootstrap_policy import options
    values,receipt=_cohort(frame,request,features)
    settings=options(request)
    count=settings['resamples']
    rng=np.random.default_rng(settings['seed'])
    means=np.empty(count,dtype=np.longdouble if np.finfo(np.longdouble).maxexp > np.finfo(np.float64).maxexp else object)
    block=receipt['resource_budget']['draw_block_rows']
    for start in range(0,count,block):
        stop=min(count,start+block)
        indices=rng.integers(0,len(values),size=(stop-start,len(values)))
        means[start:stop]=_mean_rows(values[indices])
        del indices
    observed=_mean_rows(values)
    tail=(1-settings['confidence_level'])/2
    lower,upper=_quantiles(means,[tail,1-tail])
    if settings['method']=='basic':
        with localcontext() as context:
            context.prec=1100
            lower,upper=2*observed-upper,2*observed-lower
    receipt.update(method=settings['method'],confidence_level=settings['confidence_level'],resamples=count,
        resampling_seed=settings['seed'],cohort_sampling_seed=42,coverage='pointwise',quantile_method='linear',
        tail_probability=tail,tail_replicates=count*tail,low_tail_resolution=bool(count*tail<10),
        coordinate_type='float64',measurement_precision='Mean and interval describe finite Float64 projected measurements; source precision may exceed these coordinates.')
    for key,value in [('estimate',observed),('lower',lower),('upper',upper)]:
        receipt[key],receipt[key+'_status'],receipt[key+'_text']=_display(value)
    notes=['Ordinary replacement-row bootstrap assumes independent representative observations. These are approximate pointwise mean intervals, not simultaneous coverage or null-hypothesis p-values.',
        'Source-cohort sampling uses seed42; replacement resampling uses the reported resampling seed. The interval describes the selected cohort, not an unobserved full-source resampling run.',
        'Percentile bounds use linear empirical quantiles; basic bounds reflect those quantiles around the observed mean and are not clipped to observed support.']
    if receipt['constant']:notes.insert(0,'Constant empirical data yields a zero-width interval; this does not establish zero population uncertainty.')
    if receipt['assumption_status']=='unverified_assumptions':notes.insert(0,'Observation independence is unverified. Time-dependent or grouped observations need design-specific resampling.')
    if receipt['low_tail_resolution']:notes.insert(0,'Few replacement replicates support each interval tail; increase resamples or use a lower confidence level.')
    if len(values)<10:notes.insert(0,'Very small empirical cohorts can provide poor bootstrap coverage even with many resamples.')
    if any(receipt[key+'_status']!='finite' for key in ['estimate','lower','upper']):notes.insert(0,'Some original-unit interval values overflow or underflow Float64; null numbers retain explicit arithmetic status and text.')
    row={key:value for key,value in receipt.items() if key!='resource_budget'}
    result.update(used_rows=len(values),dropped_rows=len(frame)-len(values),bootstrap_interval=receipt,
        metrics=[{'label':label,'value':receipt[key],'status':receipt[key+'_status'],'text':receipt[key+'_text']}
                 for label,key in [('Mean estimate','estimate'),('CI lower','lower'),('CI upper','upper')]],
        tables=[{'title':'Bootstrap mean interval','columns':list(row),'rows':[row]}],plot=None,
        notes=notes+list(result.get('notes',[])))
    return result
