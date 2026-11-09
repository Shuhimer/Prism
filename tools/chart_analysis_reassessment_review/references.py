"""Independent small-fixture references for protocol/UI evidence."""
import itertools
import math
import numpy as np
from scipy import stats


def welch_pair(first,second,confidence):
    first=np.asarray(first,dtype=float);second=np.asarray(second,dtype=float)
    if len(first)<2 or len(second)<2:return None
    a=float(np.var(first,ddof=1))/len(first)
    b=float(np.var(second,ddof=1))/len(second)
    # A zero total standard error cannot be repaired by an epsilon substitution.
    if not a+b>0:return None
    se=math.sqrt(a+b);degrees=(a+b)**2/(a*a/(len(first)-1)+b*b/(len(second)-1))
    effect=float(np.mean(first)-np.mean(second));statistic=effect/se
    half=float(stats.t.ppf((1+confidence)/2,degrees))*se
    return {'estimate':effect,'standard_error':se,'df':degrees,'statistic':statistic,
        'p_value':float(2*stats.t.sf(abs(statistic),degrees)),
        'ci_lower':effect-half,'ci_upper':effect+half}


def holm_with_unavailable(p_values):
    """Requested family size includes unavailable hypotheses; no false zero p."""
    family=len(p_values);ordered=sorted((p,i) for i,p in enumerate(p_values) if p is not None)
    adjusted=[None]*family;previous=0.
    for rank,(p,index) in enumerate(ordered):
        previous=max(previous,min(1.,(family-rank)*p));adjusted[index]=previous
    return adjusted


def welch_family(columns,group_order,confidence):
    records=[]
    for feature,groups in columns.items():
        for first,second in itertools.combinations(group_order,2):
            value=welch_pair(groups[first],groups[second],confidence)
            records.append({'feature':feature,'first':first,'second':second,'reference':value})
    adjusted=holm_with_unavailable([r['reference']['p_value'] if r['reference'] else None for r in records])
    for record,p in zip(records,adjusted):record['holm_p_value']=p
    return records


def kaplan_meier(observations):
    """Direct risk-set counting on a tiny fixture, independent of plotting code."""
    survival=1.;rows=[]
    for time in sorted({time for time,_ in observations}):
        risk=sum(duration>=time for duration,_ in observations)
        events=sum(duration==time and event==1 for duration,event in observations)
        censored=sum(duration==time and event==0 for duration,event in observations)
        survival*=1-events/risk
        rows.append({'time':time,'at_risk':risk,'events':events,'censored':censored,'survival':survival})
    return rows
