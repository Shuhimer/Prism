"""Pure same-evaluation residual artifacts; never fit, split or fetch source rows."""
from decimal import Decimal, localcontext
import math
import numpy as np
from scipy.stats import norm
from .evaluation import public_evaluation

KEYS = ('residual_vs_fitted','residual_distribution','residual_qq')
MAX_POINTS = 5000
SUMMARY = [('Mean residual','mean_residual_text'),('MAE','mae_text'),('RMSE','rmse_text'),('Minimum residual','min_residual_text'),('Maximum residual','max_residual_text')]
POLICY = 'Finite Float64 evaluation inputs; extended-precision subtraction, compensated engineering-scale summaries with tiny-residue recovery. Not arbitrary-precision arithmetic.'


def _value(text):
    try:
        value = Decimal(str(text))
        if not value.is_finite():
            raise ValueError()
        raw = float(value)
        return {'value':raw if math.isfinite(raw) else None,'value_text':str(text),'value_status':'overflow' if not math.isfinite(raw) else 'underflow' if raw == 0 and value != 0 else 'finite'}
    except (ValueError,ArithmeticError):
        return {'value':None,'value_text':None,'value_status':'unavailable'}


def _safe_evaluation(evaluation):
    return {k:v for k,v in (public_evaluation(evaluation) or {}).items() if not isinstance(v,float) or math.isfinite(v)}


def _component(status,reason,plot,tables,metrics,receipt,evaluation,notes=()):
    return {'status':status,'reason':reason,'plot':plot,'tables':tables,'metrics':metrics,'receipt':receipt,'evaluation':_safe_evaluation(evaluation),
            'notes':['Residual = actual minus prediction. Descriptive model diagnostics, not assumption tests, causal effects or prediction intervals. Derived axes never select source rows.',
                     'Engineering Float64 coordinates can merge nearby values or underflow across mixed scales; raw text and numeric statuses remain authoritative.',*notes]}


def unavailable(reason,*,evaluation=None,evaluation_rows=0):
    return {key:_component('unavailable',reason,None,[],[],{'evaluation_rows':evaluation_rows,'statistics_scope':'unavailable'},evaluation) for key in KEYS}


def _scale(values):
    magnitude = np.max(np.abs(values)) if len(values) else np.longdouble(0)
    if magnitude == 0 or np.longdouble('1e-100') <= magnitude <= np.longdouble('1e100'):
        return 1.0
    exponent = max(-300,min(300,int(np.floor(np.log10(magnitude)))))
    return 10.0**exponent


def _text(value):
    return str(value)


def _stats(values):
    scale = _scale(values)
    normalized = np.asarray(values/np.longdouble(scale),dtype=np.float64)
    lost = (normalized == 0) & (values != 0)
    with localcontext() as context:
        context.prec = 120
        factor = Decimal.from_float(scale)
        total = Decimal.from_float(math.fsum(map(float,normalized)))*factor
        absolute = Decimal.from_float(math.fsum(map(float,np.abs(normalized))))*factor
        if np.any(lost):
            total += Decimal.from_float(math.fsum(float(v) for v in values[lost]))
            absolute += Decimal.from_float(math.fsum(abs(float(v)) for v in values[lost]))
        rmse = Decimal.from_float(math.sqrt(math.fsum(float(v)*float(v) for v in normalized)/len(values)))*factor
        return {'mean_residual_text':str(total/len(values)),'mae_text':str(absolute/len(values)),'rmse_text':str(rmse),
                'min_residual_text':_text(np.min(values)),'max_residual_text':_text(np.max(values))},scale,normalized,int(np.count_nonzero(lost))


def _indices(n,maximum,mandatory=()):
    maximum = max(1,min(int(maximum),MAX_POINTS,n))
    selected = list(dict.fromkeys(int(i) for i in mandatory))[:maximum]
    for i in np.linspace(0,n-1,min(n,maximum),dtype=np.int64):
        if len(selected) == maximum:
            break
        if int(i) not in selected:
            selected.append(int(i))
    return sorted(selected)


def _quantile(sorted_values,p):
    position = (len(sorted_values)-1)*p
    lower,upper = int(math.floor(position)),int(math.ceil(position))
    with localcontext() as context:
        context.prec = 120
        fraction = Decimal(str(position-lower))
        return str(Decimal(_text(sorted_values[lower]))*(1-fraction)+Decimal(_text(sorted_values[upper]))*fraction)


def _hazen(rank,n):
    return float(norm.ppf((rank-.5)/n)) if rank <= n/2 else float(norm.isf((n-rank+.5)/n))


def evaluate(actual,predicted,*,evaluation=None,max_points=MAX_POINTS):
    """Inputs are the complete already-chosen evaluation cohort, not display rows."""
    try:
        actual,predicted = np.asarray(actual,dtype=np.float64),np.asarray(predicted,dtype=np.float64)
        if actual.ndim != 1 or predicted.ndim != 1 or actual.shape != predicted.shape:
            return unavailable('Actual and predicted arrays must be aligned one-dimensional evaluation values.',evaluation=evaluation)
        if not isinstance(max_points,int) or isinstance(max_points,bool) or max_points < 1:
            return unavailable('Residual display budget must be a positive integer.',evaluation=evaluation,evaluation_rows=len(actual))
    except (TypeError,ValueError,OverflowError):
        return unavailable('Residual evaluation values cannot be represented as finite numeric coordinates.',evaluation=evaluation)
    valid = np.isfinite(actual)&np.isfinite(predicted)
    original_n = len(actual)
    actual,predicted = actual[valid].astype(np.longdouble),predicted[valid].astype(np.longdouble)
    if not len(actual):
        return unavailable('No finite actual/prediction evaluation pairs.',evaluation=evaluation,evaluation_rows=original_n)
    residual = actual-predicted
    if not np.isfinite(residual).all():
        return unavailable('Extended arithmetic cannot represent the finite evaluation differences on this platform.',evaluation=evaluation,evaluation_rows=original_n)
    stats,yscale,ynorm,limited = _stats(residual)
    xscale = _scale(predicted)
    xnorm = np.asarray(predicted/np.longdouble(xscale),dtype=np.float64)
    ordered = np.sort(residual)
    stats.update(evaluation_rows=original_n,valid_rows=len(residual),excluded_rows=original_n-len(residual),fitted_coordinate_scale=xscale,residual_coordinate_scale=yscale,
                 numeric_policy=POLICY,coordinate_limited_rows=int(np.count_nonzero(((ynorm==0)&(residual!=0))|((xnorm==0)&(predicted!=0)))),residual_q1_text=_quantile(ordered,.25),median_residual_text=_quantile(ordered,.5),residual_q3_text=_quantile(ordered,.75))
    chosen = _indices(len(residual),max_points,[np.argmin(residual),np.argmax(residual),np.argmin(predicted),np.argmax(predicted)])
    scatter = [{'x':float(xnorm[i]),'y':float(ynorm[i]),'actual_text':_text(actual[i]),'predicted_text':_text(predicted[i]),'residual_text':_text(residual[i])} for i in chosen]
    bins = 1 if np.min(ynorm) == np.max(ynorm) else 20
    if bins == 1:
        histogram = [{'lower':float(ynorm[0]),'upper':float(ynorm[0]),'count':len(residual),'upper_inclusive':True}]
    else:
        counts,edges = np.histogram(ynorm,bins=bins)
        histogram = [{'lower':float(edges[i]),'upper':float(edges[i+1]),'count':int(counts[i]),'upper_inclusive':i==len(counts)-1} for i in range(len(counts))]
    prediction_bins = []
    if np.min(xnorm) == np.max(xnorm):
        prediction_bins = [{'bin':1,'lower':float(xnorm[0]),'upper':float(xnorm[0]),'count':len(residual),**{k:stats[k] for k in ['mean_residual_text','mae_text','rmse_text']}}]
    else:
        edges = np.linspace(np.min(xnorm),np.max(xnorm),11)
        assignments = np.clip(np.searchsorted(edges,xnorm,side='right')-1,0,9)
        for i in range(10):
            subset = residual[assignments==i]
            details = _stats(subset)[0] if len(subset) else {k:None for k in ['mean_residual_text','mae_text','rmse_text']}
            prediction_bins.append({'bin':i+1,'lower':float(edges[i]),'upper':float(edges[i+1]),'count':len(subset),**details})
    qq_indices = _indices(len(ordered),max_points,[0,len(ordered)-1])
    qq = [{'rank':i+1,'x':_hazen(i+1,len(ordered)),'y':float(ordered[i]/np.longdouble(yscale)),'residual_text':_text(ordered[i]),
           'tie_count':int(np.searchsorted(ordered,ordered[i],side='right')-np.searchsorted(ordered,ordered[i],side='left'))} for i in qq_indices]
    return build_from_aggregates(stats,prediction_bins=prediction_bins,residual_hist=histogram,scatter_points=scatter,qq_points=qq,evaluation=evaluation,max_points=max_points)


def build_from_aggregates(summary,*,prediction_bins=None,residual_hist=None,scatter_points=None,qq_points=None,evaluation=None,max_points=MAX_POINTS):
    """Format independently computed full-cohort summaries and bounded SQL rows.

    None for a component's required population evidence means unavailable; never
    reconstruct full statistics from the bounded scatter/QQ display sample.
    """
    n = int(summary.get('valid_rows',0))
    if n < 1:
        return unavailable('No finite full-evaluation summary is available.',evaluation=evaluation,evaluation_rows=int(summary.get('evaluation_rows',0)))
    xscale,yscale = float(summary['fitted_coordinate_scale']),float(summary['residual_coordinate_scale'])
    if not all(math.isfinite(v) and v>0 for v in [xscale,yscale]):
        return unavailable('Full-evaluation engineering scales are unavailable.',evaluation=evaluation,evaluation_rows=int(summary.get('evaluation_rows',n)))
    receipt = {'evaluation_rows':int(summary.get('evaluation_rows',n)),'valid_rows':n,'excluded_rows':int(summary.get('excluded_rows',0)),
               'residual_definition':'actual - prediction','statistics_scope':'full evaluation cohort before display reduction','fitted_coordinate_scale':xscale,'residual_coordinate_scale':yscale,
               'numeric_policy':summary.get('numeric_policy',POLICY),'coordinate_limited_rows':summary.get('coordinate_limited_rows'),
               'display_policy':'Deterministic bounded display; full evaluation statistics unchanged.'}
    rows = [{'statistic':label,**_value(summary.get(key))} for label,key in SUMMARY]
    table = {'title':'Residual summary','columns':['statistic','value','value_text','value_status'],'rows':rows}
    metrics = [{'label':row['statistic'],**{k:row[k] for k in ['value','value_text','value_status']}} for row in rows[:3]]
    result = {key:_component('unavailable','Full evaluation data for this diagnostic were not supplied.',None,[table],metrics,{**receipt,'displayed_rows':0},evaluation) for key in KEYS}
    def axis(label,scale):
        return label if scale == 1 else f'{label} (×{scale:g})'
    def raw_bound(value,scale):
        with localcontext() as context:
            context.prec = 120
            return str(Decimal(str(value))*Decimal.from_float(scale))
    if scatter_points is not None:
        points = []
        for index in _indices(len(scatter_points),max_points) if scatter_points else []:
            row = scatter_points[index]
            item = {'x':float(row['x']),'y':float(row['y']),'group':'Evaluation residual','size':1}
            for key in ['actual','predicted','residual']:
                value = _value(row.get(key+'_text'))
                item.update({key:value['value'],key+'_text':value['value_text'],key+'_status':value['value_status']})
            item['residual_coordinate_status'] = 'underflow' if item['y']==0 and item['residual_text'] is not None and Decimal(item['residual_text'])!=0 else 'finite'
            item['fitted_coordinate_status'] = 'underflow' if item['x']==0 and item['predicted_text'] is not None and Decimal(item['predicted_text'])!=0 else 'finite'
            if math.isfinite(item['x']) and math.isfinite(item['y']):
                points.append(item)
        tables = [table]
        if prediction_bins is not None and sum(row['count'] for row in prediction_bins)==n:
            binrows = []
            for row in prediction_bins:
                formatted = {'bin':int(row['bin']),'lower_text':raw_bound(row['lower'],xscale),'upper_text':raw_bound(row['upper'],xscale),'count':int(row['count'])}
                for key in ['mean_residual','mae','rmse']:
                    value = _value(row.get(key+'_text'))
                    formatted.update({key:value['value'],key+'_text':value['value_text'],key+'_status':value['value_status']})
                binrows.append(formatted)
            tables.append({'title':'Prediction-bin residual summary','columns':['bin','lower_text','upper_text','count',*sum(([k,k+'_text',k+'_status'] for k in ['mean_residual','mae','rmse']),[])],'rows':binrows})
        if points:
            result['residual_vs_fitted'] = _component('available',None,{'kind':'scatter','x_label':axis('Fitted value',xscale),'y_label':axis('Residual: actual − prediction',yscale),'data':points,'selections':[]},tables,metrics,{**receipt,'displayed_rows':len(points)},evaluation)
    if residual_hist is not None and (any(row['count']<0 for row in residual_hist) or sum(row['count'] for row in residual_hist)!=n):
        result['residual_distribution']['reason'] = 'Residual histogram counts do not match the full valid evaluation cohort.'
    if residual_hist is not None and all(row['count']>=0 for row in residual_hist) and sum(row['count'] for row in residual_hist)==n:
        histrows,data = [],[]
        for i,row in enumerate(residual_hist):
            low,high = raw_bound(row['lower'],yscale),raw_bound(row['upper'],yscale)
            closed = bool(row.get('upper_inclusive',i==len(residual_hist)-1))
            histrows.append({'bin':i+1,'lower_text':low,'upper_text':high,'count':int(row['count']),'fraction':row['count']/n,'upper_inclusive':closed})
            data.append({'label':f'[{row["lower"]:.4g}, {row["upper"]:.4g}{"]" if closed else ")"}','value':int(row['count']),'count':int(row['count'])})
        result['residual_distribution'] = _component('available',None,{'kind':'bar','x_label':axis('Residual bins',yscale),'y_label':'Evaluation rows','data':data,'selections':[]},[table,{'title':'Residual histogram','columns':['bin','lower_text','upper_text','count','fraction','upper_inclusive'],'rows':histrows}],metrics,{**receipt,'displayed_rows':len(data),'bins':len(data)},evaluation)
    if qq_points is not None and qq_points:
        points = []
        group_key = '["Residuals"]'
        ordered_rows = sorted(qq_points,key=lambda row:row['rank'])
        ranks = [int(row['rank']) for row in ordered_rows]
        if min(ranks)!=1 or max(ranks)!=n or len(set(ranks))!=len(ranks):
            result['residual_qq']['reason'] = 'Full residual rank evidence must preserve both evaluation tails and unique ranks.'
            return result
        numeric_rows = [_value(row.get('residual_text')) for row in ordered_rows]
        if any(value['value_text'] is None for value in numeric_rows) or any(Decimal(a['value_text'])>Decimal(b['value_text']) for a,b in zip(numeric_rows,numeric_rows[1:])):
            result['residual_qq']['reason'] = 'Full residual rank order is inconsistent with original-unit residual values.'
            return result
        lower_quartile,upper_quartile = _value(summary.get('residual_q1_text')),_value(summary.get('residual_q3_text'))
        if lower_quartile['value_text'] is not None and upper_quartile['value_text'] is not None and Decimal(lower_quartile['value_text'])>Decimal(upper_quartile['value_text']):
            result['residual_qq']['reason'] = 'Full evaluation quartiles are not ordered; no residual reference line is inferred.'
            return result
        for index in _indices(len(ordered_rows),max_points,[0,len(ordered_rows)-1]):
            row = ordered_rows[index]
            rank = int(row['rank'])
            value = _value(row.get('residual_text'))
            if not 1<=rank<=n or value['value_text'] is None:
                continue
            coordinate = _value(str(Decimal(value['value_text'])/Decimal.from_float(yscale)))
            points.append({'x':_hazen(rank,n),'y':coordinate['value'],'rank':rank,'group_n':n,'observed':value['value'],'observed_text':value['value_text'],'observed_status':value['value_status'],
                           'coordinate_status':coordinate['value_status'],'group':'Residuals','group_key':group_key,'label':'Residuals','tie_count':row.get('tie_count')})
        if points and all(p['y'] is not None for p in points):
            line = []
            q1,q3 = _value(summary.get('residual_q1_text')),_value(summary.get('residual_q3_text'))
            if n>=2 and q1['value_text'] is not None and q3['value_text'] is not None:
                with localcontext() as context:
                    context.prec = 120
                    a,b = Decimal(q1['value_text']),Decimal(q3['value_text'])
                    slope = (b-a)/Decimal.from_float(float(norm.ppf(.75)-norm.ppf(.25)))
                    intercept = (a+b)/2
                    x0,x1 = _hazen(1,n),_hazen(n,n)
                    segment = {'group':'Residuals','group_key':group_key,'label':'Residuals','x0':x0,'x1':x1,'y0':float((intercept+slope*Decimal.from_float(x0))/Decimal.from_float(yscale)),'y1':float((intercept+slope*Decimal.from_float(x1))/Decimal.from_float(yscale))}
                    for name,value in [('q1',a),('q3',b),('slope',slope),('intercept',intercept)]:
                        rendered = _value(str(value))
                        segment.update({name:rendered['value'],name+'_text':rendered['value_text'],name+'_status':rendered['value_status']})
                    line.append(segment)
            quantiles = [{'probability':p,**_value(summary.get(key))} for p,key in [(0,'min_residual_text'),(.25,'residual_q1_text'),(.5,'median_residual_text'),(.75,'residual_q3_text'),(1,'max_residual_text')]]
            qq = {'source_rows':n,'valid_rows':n,'excluded_rows':0,'displayed_rows':len(points),'max_points':min(max_points,MAX_POINTS),'thinned':len(points)<n,'y_coordinate_scale':yscale,'derived_residual':True,
                  'groups':[{'group':'Residuals','group_key':group_key,'label':'Residuals','source_rows':n,'valid_rows':n,'excluded_rows':0,'displayed_rows':len(points),'status':'singleton' if n==1 else 'constant' if _value(summary.get('min_residual_text'))['value_text'] is not None and _value(summary.get('max_residual_text'))['value_text'] is not None and Decimal(summary['min_residual_text'])==Decimal(summary['max_residual_text']) else 'regular'}],
                  'reference_segments':line,'plotting_positions':'Hazen: (rank-0.5)/evaluation_N','reference_line':'Full-evaluation type-7 Q1/Q3 quartile line',
                  'projection_warning':receipt['numeric_policy'],'display_policy':receipt['display_policy'],'derived_brush':False}
            plot = {'kind':'qq','x_label':'Theoretical standard-normal quantile (Hazen)','y_label':axis('Residual: actual − prediction',yscale),'data':points,'qq':qq,'selections':[]}
            result['residual_qq'] = _component('available',None,plot,[table,{'title':'Residual quantiles','columns':['probability','value','value_text','value_status'],'rows':quantiles}],metrics,{**receipt,'displayed_rows':len(points),'plotting_positions':qq['plotting_positions'],'reference_line':qq['reference_line']},evaluation)
    return result
