"""Classical equal-variance one-way ANOVA from bounded stable group moments."""
from decimal import Decimal,localcontext
import math
import numpy as np
import pandas as pd
from scipy.stats import f
from fastapi import HTTPException
from .mean_inference import summarize


def evaluate(summaries,labels):
    if not 2<=len(summaries)<=20 or any(s['n']<2 for s in summaries):
        raise HTTPException(422,'Classical ANOVA requires 2–20 source groups and at least two finite measurements in every group.')
    with localcontext() as context:
        context.prec=1600
        n=sum(s['n'] for s in summaries);k=len(summaries)
        grand=sum(Decimal(s['n'])*s['mean'] for s in summaries)/n
        between=sum(Decimal(s['n'])*(s['mean']-grand)**2 for s in summaries)
        within=sum(Decimal(s['n']-1)*s['variance'] for s in summaries)
        status='computed' if within>0 else 'unavailable_zero_within_variance'
        statistic=between*(n-k)/(within*(k-1)) if within else None
        numeric=None if statistic is None else float(statistic)
        p=None if statistic is None else float(f.sf(numeric,k-1,n-k))
        def put(name,value):
            numeric=None if value is None else float(value)
            return {name:numeric if numeric is None or math.isfinite(numeric) else None,name+'_status':'unavailable' if value is None else 'overflow' if not math.isfinite(numeric) else 'underflow' if numeric==0 and value else 'finite',name+'_text':None if value is None else format(value,'.40g')}
        return {'test_status':status,'method':'classical_equal_variance_oneway','group_count':k,'n':n,'df_between':k-1,'df_within':n-k,
            **put('statistic',statistic),**put('between_ss',between),**put('within_ss',within),
            'p_value':p,'p_status':'unavailable' if p is None else 'underflow' if p==0 else 'finite',
            'groups':labels,'numeric_policy':'Finite Float64 observations; exact signed raw means and stable centered sample variances; Decimal1600 sums-of-squares ratio before Float64 F survival function.',
            'assumptions':'Independent representative observations, normal group errors and equal population variances; no Welch substitution or epsilon variance.'}


def _result(result,request,rows,summaries,total):
    receipt=evaluate(summaries,[row['group'] for row in rows])
    result.update(method=request.method,used_rows=receipt['n'],dropped_rows=total-receipt['n'],anova_test=receipt,
        metrics=[{'label':'검정 통계량','value':receipt['statistic'],'status':receipt['statistic_status'],'text':receipt['statistic_text']},{'label':'p-value','value':receipt['p_value'],'status':receipt['p_status']}],
        tables=[{'title':'집단별 요약','columns':list(dict.fromkeys(key for row in rows for key in row)),'rows':rows},
                {'title':'Classical ANOVA','columns':[key for key in receipt if key!='groups'],'rows':[{key:value for key,value in receipt.items() if key!='groups'}]}],
        notes=[receipt['assumptions'],receipt['numeric_policy'],'Full eligible groups retained; zero within-group variance yields unavailable F/p rather than a method switch or invented probability.'])
    return result


def run_sql(connection,source,request,profile,result):
    from ... import engine as e
    from .sql_mean_summary import collect
    columns={c['name']:c for c in profile['columns']}
    if request.group not in columns or request.group in request.features:raise HTTPException(422,'Select a separate group column.')
    if columns[request.group].get('numeric'):
        source=f'SELECT * FROM ({source}) WHERE {e.finite(request.group)} IS NOT NULL'
    rows,summaries=collect(connection,source,request.features[0],request.group)
    return _result(result,request,rows,summaries,profile['rows'])


def run_frame(frame,request,features,result):
    if request.group not in frame or request.group in features:raise HTTPException(422,'Select a separate group column.')
    valid=frame[request.group].notna()
    if pd.api.types.is_numeric_dtype(frame[request.group]):valid &= np.isfinite(frame[request.group])
    rows=[];summaries=[]
    with localcontext() as context:
        context.prec=1600
        for label,part in frame.loc[valid].groupby(request.group,sort=True,observed=True):
            values=part[features[0]].to_numpy(dtype=float);values=values[np.isfinite(values)]
            if len(values)<2:raise HTTPException(422,'Classical ANOVA requires at least two finite measurements in every source group.')
            summary=summarize(values);summaries.append(summary)
            def number(value):
                x=float(value)
                return x if math.isfinite(x) else None
            rows.append({'group':str(label),'count':len(values),'mean':number(summary['mean']),'std':number(summary['variance'].sqrt()),'mean_text':format(summary['mean'],'.40g'),'variance_text':format(summary['variance'],'.40g')})
    return _result(result,request,rows,summaries,len(frame))
