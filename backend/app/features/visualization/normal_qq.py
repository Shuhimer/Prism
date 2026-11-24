"""Full native order statistics with bounded normal Q-Q display and quartile lines."""
from decimal import Decimal, localcontext
import math
import json

from fastapi import HTTPException
from scipy.stats import norm

from ... import engine as e
from ...charts import selection
from ..analytics.categorical import allowed_dtype

GROUP_LIMIT = 12
POINT_LIMIT = 20000


def normal_quantile(rank, n):
    # Evaluate the smaller tail directly: 1-p would round to one for large N.
    return float(norm.ppf((rank-.5)/n)) if rank <= n/2 else float(norm.isf((n-rank+.5)/n))


def _native_key(name, dtype):
    column = e.ident(name)
    return f"CASE WHEN {column}=0 THEN '0.0' ELSE CAST({column} AS VARCHAR) END" if dtype.upper() in {'FLOAT','REAL','DOUBLE','FLOAT4','FLOAT8'} else f'CAST({column} AS VARCHAR)'


def _condition(name, key, dtype):
    floating = dtype.upper() in {'FLOAT','REAL','DOUBLE','FLOAT4','FLOAT8'}
    if key is not None and floating and key.lower() == 'nan':
        # A numeric grouping key may be NaN even though measurements are finite.
        # Preserve that categorical group across the native engine spellings.
        values = ['nan','NaN']
    else:
        values = ['0.0','-0.0'] if key is not None and floating and Decimal(key) == 0 else [key]
    return {'column': name, 'operator': 'in', 'values': values}


def _render(value):
    raw = float(value)
    status = 'overflow' if not math.isfinite(raw) else 'underflow' if raw == 0 and value != 0 else 'finite'
    return None if status == 'overflow' else raw, format(value,'f'), status


def _quotas(counts, maximum):
    quotas = [min(2,n) for n in counts]
    if sum(quotas) > maximum:
        raise HTTPException(422, f'QQ display budget must be at least {sum(quotas)} to preserve both tails of every finite group. Increase max_points or filter groups.')
    extra = min(maximum,sum(counts))-sum(quotas)
    capacities = [n-q for n,q in zip(counts,quotas)]
    total = sum(capacities)
    if total:
        allocation = [extra*capacity//total for capacity in capacities]
        remainder = extra-sum(allocation)
        for i in sorted(range(len(counts)),key=lambda i: (-(extra*capacities[i]%total),i))[:remainder]:
            allocation[i] += 1
        quotas = [q+a for q,a in zip(quotas,allocation)]
    return quotas


def _quartile_targets(n, numerator):
    lower, residue = divmod((n-1)*numerator,4)
    return lower+1, lower+1+(residue != 0), Decimal(residue)/4


def run(source,result,*,include_selections=True):
    c = source.config
    if c.metric is not None:
        raise HTTPException(422,'QQ requires an original numeric measurement; materialize saved metric formulas first.')
    if c.y not in source.columns or not e.numeric(source.columns[c.y]):
        raise HTTPException(422,'QQ requires one numeric measured column.')
    if not 1 <= c.max_points <= POINT_LIMIT:
        raise HTTPException(422,'QQ max_points must be between 1 and 20000; this is a deterministic display budget, not source sampling.')
    dtype = source.connection.execute(f'DESCRIBE SELECT {e.ident(c.y)} FROM ({source.sql})').fetchone()[1]
    group_type = source.connection.execute(f'DESCRIBE SELECT {e.ident(c.group)} FROM ({source.sql})').fetchone()[1] if c.group else 'VARCHAR'
    if c.group and not allowed_dtype(group_type):
        raise HTTPException(422,'QQ comparison groups require scalar categorical values.')
    group = _native_key(c.group,group_type) if c.group else "'All'"
    measure = e.ident(c.y)
    key = _native_key(c.y,dtype)
    base = f'SELECT {group} AS g,{measure} AS v,{key} AS k FROM ({source.sql}) AS qq_input'
    error = 'QQ supports at most 12 groups including missing groups. Filter comparison groups; groups are never silently omitted.'
    prefix = source.rows(f'SELECT DISTINCT g FROM (SELECT g FROM ({base}) LIMIT 10000) LIMIT {GROUP_LIMIT+1}')
    if len(prefix) > GROUP_LIMIT:
        raise HTTPException(422,error)
    finite = 'v IS NOT NULL AND isfinite(v)'
    groups = source.rows(f'SELECT g,count(*) AS source_n,count(*) FILTER(WHERE {finite}) AS n,CAST(min(v) FILTER(WHERE {finite}) AS VARCHAR) AS lo,CAST(max(v) FILTER(WHERE {finite}) AS VARCHAR) AS hi FROM ({base}) GROUP BY g ORDER BY g NULLS FIRST LIMIT {GROUP_LIMIT+1}')
    if len(groups) > GROUP_LIMIT:
        raise HTTPException(422,error)
    valid_n = sum(g['n'] for g in groups)
    if not valid_n:
        raise HTTPException(422,'QQ requires at least one finite measured value.')
    counts = [g['n'] for g in groups]
    quotas = _quotas(counts,c.max_points)
    has_null = any(g['g'] is None for g in groups)
    def label(value):
        return '(결측)' if value is None else json.dumps(value,ensure_ascii=False) if has_null or value == '' else value
    display_targets, all_targets = {}, []
    for i,(g,q) in enumerate(zip(groups,quotas)):
        n = g['n']
        ranks = {1} if q == 1 else {1+j*(n-1)//(q-1) for j in range(q)} if q else set()
        display_targets[i] = ranks
        targets = set(ranks)
        if n >= 2:
            for numerator in [1,3]:
                lower,upper,_ = _quartile_targets(n,numerator)
                targets.update([lower,upper])
        all_targets.extend((i,rank) for rank in sorted(targets))
    values_sql = ','.join(f'({i},{rank})' for i,rank in all_targets)
    group_ids = 'CASE ' + ' '.join(f'WHEN g IS NOT DISTINCT FROM {e.literal(g["g"])} THEN {i}' for i,g in enumerate(groups)) + ' END'
    ranked = f'SELECT {group_ids} AS gi,v,k,row_number() OVER(PARTITION BY g ORDER BY v) AS r,count(*) OVER(PARTITION BY g,v) AS ties FROM ({base}) WHERE {finite}'
    bounded = source.rows(f'WITH ranked AS ({ranked}),targets(gi,r) AS (VALUES {values_sql}) SELECT ranked.gi,ranked.r,ranked.k,CAST(ranked.v AS VARCHAR) AS text,ranked.ties FROM ranked JOIN targets ON ranked.gi=targets.gi AND ranked.r=targets.r ORDER BY ranked.gi,ranked.r')
    indexed = {(row['gi'],row['r']):row for row in bounded}
    magnitude = max(abs(Decimal(g[k])) for g in groups if g['n'] for k in ['lo','hi'])
    scale = magnitude if magnitude > Decimal('1e100') or 0 < magnitude < Decimal('1e-100') else Decimal(1)
    data,choices,receipts,lines = [],[],[],[]
    coordinate_limited = 0
    with localcontext() as context:
        context.prec = 120
        for i,g in enumerate(groups):
            n,name = g['n'],label(g['g'])
            group_key = json.dumps([g['g']],ensure_ascii=False,separators=(',',':'))
            status = 'no_finite_values' if not n else 'singleton' if n == 1 else 'constant' if Decimal(g['lo']) == Decimal(g['hi']) else 'regular'
            receipts.append({'group':g['g'],'group_key':group_key,'label':name,'source_rows':g['source_n'],'valid_rows':n,'excluded_rows':g['source_n']-n,'displayed_rows':quotas[i],'status':status})
            for rank in sorted(display_targets[i]):
                row = indexed[i,rank]
                observed = Decimal(row['text'])
                raw,text,raw_status = _render(observed)
                y,_,coordinate_status = _render(observed/scale)
                coordinate_limited += coordinate_status != 'finite'
                data.append({'x':normal_quantile(rank,n),'y':y,'rank':rank,'group_n':n,'observed':raw,'observed_text':text,'observed_status':raw_status,
                             'coordinate_status':coordinate_status,'group':g['g'],'group_key':group_key,'label':name,'tie_count':row['ties']})
                if include_selections:
                    conditions = [_condition(c.y,row['k'],dtype)]
                    if c.group:
                        conditions.append(_condition(c.group,g['g'],group_type))
                    choices.append(selection(f'{c.y}: {text} · {name} · all {row["ties"]} tied source rows',*conditions))
            if n < 2:
                continue
            quartiles = []
            for numerator in [1,3]:
                lower,upper,fraction = _quartile_targets(n,numerator)
                a,b = Decimal(indexed[i,lower]['text']),Decimal(indexed[i,upper]['text'])
                quartiles.append(a*(1-fraction)+b*fraction)
            q1,q3 = quartiles
            slope = (q3-q1)/Decimal.from_float(float(norm.ppf(.75)-norm.ppf(.25)))
            intercept = (q1+q3)/2
            x0,x1 = normal_quantile(1,n),normal_quantile(n,n)
            line = {'group':g['g'],'group_key':group_key,'label':name,'x0':x0,'x1':x1,'y0':float((intercept+slope*Decimal.from_float(x0))/scale),'y1':float((intercept+slope*Decimal.from_float(x1))/scale)}
            for name,value in [('q1',q1),('q3',q3),('slope',slope),('intercept',intercept)]:
                raw,text,status = _render(value)
                line.update({name:raw,name+'_text':text,name+'_status':status})
            lines.append(line)
    warning = 'Display uses engineering Float64 coordinates; native order, native keys and raw numeric text are preserved. Display coordinates may merge adjacent high-precision values or underflow tiny values beside a much larger scale.'
    result.update(data=data,selections=choices,x_axis_type='value',y_axis_type='value',x_label='Theoretical standard-normal quantile (Hazen)',y_label=c.y,
                  qq={'source_rows':sum(g['source_n'] for g in groups),'valid_rows':valid_n,'excluded_rows':sum(g['source_n']-g['n'] for g in groups),'displayed_rows':len(data),
                      'max_points':c.max_points,'thinned':len(data)<valid_n,'group_limit':GROUP_LIMIT,'groups':receipts,'reference_segments':lines,'y_coordinate_scale':float(scale),
                      'plotting_positions':'Hazen: (rank-0.5)/group_N','reference_line':'Full-population type-7 Q1/Q3 quartile line',
                      'display_policy':'Full native finite ranks followed by deterministic per-group rank thinning; preserve both tails.',
                      'coordinate_type':'engineering_float64','projection_warning':warning,'coordinate_limited_rows':coordinate_limited,
                      'group_policy':'Retain NULL and nonfinite numeric grouping values as categorical groups; exclude nonfinite measured values only.',
                      'derived_brush':False,'point_selection':'All native tied measurements AND optional original group; rank is not row identity.',
                      'normal_reference':'Exploratory comparison, not a normality test or Gaussian-population certification.'})
    result['note'] = 'Full filtered finite native ranks and quartiles; exact source sorting may scan and spill. Display thinning does not sample the source. Hazen normal positions and a type-7 quartile reference line. Point clicks select all native measurement ties; theoretical-axis brushing is disabled. Constant groups are flat diagnostics; singleton reference lines are unavailable.'
    return result
