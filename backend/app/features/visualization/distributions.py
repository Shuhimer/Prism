"""Bounded density estimates and binned point density over full filtered populations."""
import math
import json
from decimal import Decimal,localcontext
import numpy as np
from fastapi import HTTPException
from ... import engine as e
from ...charts import selection, range_condition, value_condition


def density2d(source,result):
    c=source.config;x=source.coordinate(c.x);y=source.coordinate(c.y)
    base=f'SELECT {x} AS x,{y} AS y FROM ({source.sql}) WHERE {x} IS NOT NULL AND {y} IS NOT NULL'
    bounds=source.rows(f'SELECT min(x) AS xmin,max(x) AS xmax,min(y) AS ymin,max(y) AS ymax FROM ({base})')[0]
    if bounds['xmin'] is None:raise HTTPException(422,'No finite coordinate pairs.')
    from .finite_edges import finite_edges,sql_bucket
    edges=[]
    for axis in ['x','y']:
        lo,hi=bounds[axis+'min'],bounds[axis+'max']
        edges.append(finite_edges(lo,hi,c.bins))
    xb,yb=edges
    bucket=lambda name,values:sql_bucket(name,values,e.literal,balanced=True)
    rows=source.rows(f'SELECT {bucket("x",xb)} AS ix,{bucket("y",yb)} AS iy,count(*) AS value FROM ({base}) GROUP BY ix,iy ORDER BY ix,iy')
    result['data']=[];result['selections']=[]
    for row in rows:
        i,j=row['ix'],row['iy'];a,b,lo,hi=map(float,(xb[i],xb[i+1],yb[j],yb[j+1]))
        result['data'].append({'x':a,'x_end':b,'y':lo,'y_end':hi,'value':row['value']})
        result['selections'].append(selection(f'{c.x}: {source.format_value(c.x,a)}–{source.format_value(c.x,b)} · {c.y}: {source.format_value(c.y,lo)}–{source.format_value(c.y,hi)}',range_condition(c.x,a,b,i==len(xb)-2),range_condition(c.y,lo,hi,j==len(yb)-2)))
    result['density2d']={'bins_requested':c.bins,'bins_actual':{'x':len(xb)-1,'y':len(yb)-1},'boundary_rule':'Distinct representable Float64 edges; [lower,upper), final bin closed; constant axis equality.', 'constant_axes':{axis:bounds[axis+'min'] for axis in ['x','y'] if bounds[axis+'min']==bounds[axis+'max']},'valid_rows':sum(row['value'] for row in rows),'excluded_rows':result['source_rows']-sum(row['value'] for row in rows),'constant_axis_policy':'One occupied bin at the observed coordinate; display strip only, no source padding or jitter.'}
    result.update(x_axis_type='time' if e.temporal(source.columns[c.x]) else 'value',y_axis_type='time' if e.temporal(source.columns[c.y]) else 'value',time_zone=source.zone,y_time_zone='UTC' if source.columns[c.y]=='DATE' else c.time_zone)
    return result


def _number(value):
    raw=float(value)
    return raw if math.isfinite(raw) else None,'overflow' if not math.isfinite(raw) else 'underflow' if raw==0 and value!=0 else 'finite'


def _coordinates(values):
    lo,hi=min(values),max(values);width=hi-lo;magnitude=max(abs(lo),abs(hi))
    origin=lo if width and lo*hi>0 and magnitude>width*1000000 else Decimal(0)
    extent=max(abs(lo-origin),abs(hi-origin))
    factor=Decimal(10)**max(-300,min(300,extent.adjusted())) if extent and (extent>Decimal('1e6') or extent<Decimal('1e-6')) else Decimal(1)
    return origin,factor


def run(source,result):
    c=source.config;value=e.finite(c.y)
    supplied_bandwidth=c.bandwidth is not None and c.bandwidth!=0
    grouped=c.x if c.kind in {'violin','box'} and c.x else c.group
    group=source.x() if grouped==c.x and c.x else e.category(grouped) if grouped else "'All'"
    end=source.x_end() if grouped==c.x and c.x else group
    base=f'SELECT {group} AS label,{end} AS x_end,{value} AS v FROM ({source.sql})'+(f' WHERE {group} IS NOT NULL' if grouped==c.x and source.axis!='category' else '')
    stats=source.bounded(f'SELECT label,x_end,count(*) AS source_n,count(v) AS n,min(v) AS lo,max(v) AS hi FROM ({base}) GROUP BY label,x_end HAVING count(v)>0 ORDER BY label',60 if c.kind=='box' else 12)
    if not stats:raise HTTPException(422,'No finite measurements remain for the distribution chart.')
    approximate=result['source_rows']>100000
    quantile='approx_quantile' if approximate else 'quantile_cont'
    has_null=any(row['label'] is None for row in stats)
    def display(row):
        if row['label'] is None:return '(결측)'
        if grouped==c.x and c.x and source.axis!='category':return source.label({'x':row['label'],'x_end':row['x_end']})
        return json.dumps(row['label'],ensure_ascii=False) if has_null or row['label']=='' else str(row['label'])
    records=[];all_measurements=[];all_densities=[]
    with localcontext() as context:
        context.prec=1600
        for row in stats:
            lo,hi=row['lo'],row['hi']
            width=hi-lo
            anchor=lo if math.isfinite(width) else 0.
            scale=width if width>0 and math.isfinite(width) else max(abs(lo),abs(hi)) if lo!=hi else 1.
            if c.kind!='box' and supplied_bandwidth:
                if not math.isfinite(c.bandwidth) or c.bandwidth<=0:raise HTTPException(422,'Supplied bandwidth must be finite and positive in measurement units.')
                scale=c.bandwidth if lo==hi else max(scale,c.bandwidth)
            predicate=f'label IS NOT DISTINCT FROM {e.literal(row["label"])} AND x_end IS NOT DISTINCT FROM {e.literal(row["x_end"])}'
            normalized=f'SELECT v,CASE WHEN isfinite(v-({e.literal(anchor)})) THEN (v-({e.literal(anchor)}))/{e.literal(scale)} ELSE v/{e.literal(scale)}-({e.literal(anchor)})/{e.literal(scale)} END AS d FROM ({base}) WHERE {predicate} AND v IS NOT NULL'
            fields=f'min(d) AS lo,max(d) AS hi,{quantile}(d,0.25) AS q1,{quantile}(d,0.5) AS median,{quantile}(d,0.75) AS q3'
            if c.kind!='box':fields+=',stddev_samp(d) AS std'
            fitted=source.rows(f'SELECT {fields} FROM ({normalized})')[0]
            a,s=Decimal.from_float(anchor),Decimal.from_float(scale)
            restore=lambda x:a+s*Decimal.from_float(float(x))
            key=json.dumps([row['label'],row['x_end']],ensure_ascii=False,separators=(',',':'))
            record={'label':display(row),'group_key':key,'group_value':row['label'],'source_rows':row['source_n'],'valid_rows':row['n'],'excluded_rows':row['source_n']-row['n'],
                    'x':row['label'],'x_end':row['x_end'],'count':row['n'],'quantile_method':'tdigest_approximate' if approximate else 'type7_exact'}
            cond=[source.choice({'x':row['label'],'x_end':row['x_end']})] if grouped==c.x and c.x else [value_condition(grouped,row['label'])] if grouped else []
            record['choice']=selection(record['label'],*cond)
            if c.kind=='box':
                lower=fitted['q1']-1.5*(fitted['q3']-fitted['q1']);upper=fitted['q3']+1.5*(fitted['q3']-fitted['q1'])
                limits=source.rows(f'''SELECT min(v) FILTER(WHERE d>={lower!r}) AS lo,max(v) FILTER(WHERE d<={upper!r}) AS hi,
                    count(*) FILTER(WHERE d<{lower!r}) AS lower_n,count(*) FILTER(WHERE d>{upper!r}) AS upper_n FROM ({normalized})''')[0]
                total=limits['lower_n']+limits['upper_n']
                ranks=sorted({1+i*(total-1)//(min(50,total)-1) for i in range(min(50,total))}) if total>1 else [1] if total else []
                ranked=f'SELECT d,CAST(v AS VARCHAR) AS value_text,row_number() OVER(ORDER BY v) AS rn FROM ({normalized}) WHERE d<{lower!r} OR d>{upper!r}'
                points=source.rows(f'SELECT d,value_text FROM ({ranked}) WHERE rn IN ({",".join(map(str,ranks))}) ORDER BY rn') if ranks else []
                values=[Decimal.from_float(limits['lo']),restore(fitted['q1']),restore(fitted['median']),restore(fitted['q3']),Decimal.from_float(limits['hi'])]
                outliers=[Decimal(point['value_text']) for point in points]
                record.update(raw_values=values,raw_outliers=outliers,outlier_count=total,displayed_outlier_count=len(points),omitted_outlier_count=total-len(points),
                              lower_outlier_count=limits['lower_n'],upper_outlier_count=limits['upper_n'],displayed_lower_outliers=sum(point['d']<lower for point in points),displayed_upper_outliers=sum(point['d']>upper for point in points))
                all_measurements.extend(values+outliers)
            else:
                std=fitted['std'] or 0.
                bandwidth=c.bandwidth/scale if supplied_bandwidth else 1.06*std*row['n']**(-.2)
                if not math.isfinite(bandwidth) or bandwidth<=0:raise HTTPException(422,'Automatic density bandwidth requires variation in every group; supply a positive bandwidth, use a histogram, or filter constant groups.')
                width_n=fitted['hi']-fitted['lo']
                if width_n:
                    counts=source.rows(f'SELECT least(127,greatest(0,CAST(floor((d-({fitted["lo"]!r}))/{width_n!r}*128) AS INTEGER))) AS bin,count(*) AS n FROM ({normalized}) GROUP BY bin')
                    centers=np.linspace(fitted['lo']+width_n/256,fitted['hi']-width_n/256,128);weights=np.zeros(128)
                    for item in counts:weights[item['bin']]=item['n']
                else:centers=np.array([fitted['lo']]);weights=np.array([row['n']],dtype=float)
                grid=np.linspace(fitted['lo']-3*bandwidth,fitted['hi']+3*bandwidth,128)
                with np.errstate(over='ignore',under='ignore',invalid='ignore'):
                    density=np.sum(np.exp(-.5*((grid[:,None]-centers[None,:])/bandwidth)**2)*weights[None,:],axis=1)/(row['n']*bandwidth*np.sqrt(2*np.pi))
                if not np.all(np.isfinite(density)) or np.max(density)<=0:raise HTTPException(422,'The fixed density grid cannot resolve this supplied bandwidth. Increase bandwidth or narrow the filtered range; no bandwidth floor is silently substituted.')
                raw_grid=[restore(x) for x in grid];raw_density=[Decimal.from_float(float(y))/s for y in density]
                bw=s*Decimal.from_float(bandwidth);raw_bw,status=_number(bw)
                record.update(raw_grid=raw_grid,raw_density=raw_density,raw_median=restore(fitted['median']),bandwidth=raw_bw,bandwidth_text=str(bw),bandwidth_status=status,bandwidth_normalized=bandwidth,
                              bandwidth_mode='supplied' if supplied_bandwidth else 'normal_reference_automatic',bandwidth_requested=c.bandwidth,bin_count=128,grid_points=128)
                all_measurements.extend(raw_grid);all_densities.extend(raw_density)
            records.append(record)
        origin,factor=_coordinates(all_measurements)
        _,density_factor=_coordinates(all_densities) if all_densities else (Decimal(0),Decimal(1))
        # Density is nonnegative and has an absolute zero; it is scaled, never shifted.
        if all_densities:
            magnitude=max(all_densities)
            density_factor=Decimal(10)**max(-300,min(300,magnitude.adjusted())) if magnitude and (magnitude>Decimal('1e6') or magnitude<Decimal('1e-6')) else Decimal(1)
        data=[];choices=[];receipts=[]
        for record in records:
            choice=record.pop('choice')
            common={key:record[key] for key in ['label','x','x_end','count','group_key','group_value','source_rows','excluded_rows']}
            if c.kind=='box':
                values=record.pop('raw_values');outliers=record.pop('raw_outliers')
                data.append({**common,'values':[float((v-origin)/factor) for v in values],'values_text':[str(v) for v in values],'values_status':[_number(v)[1] for v in values],
                             'outliers':[float((v-origin)/factor) for v in outliers],'outlier_texts':[str(v) for v in outliers],'outlier_statuses':[_number(v)[1] for v in outliers],
                             **{key:record[key] for key in ['outlier_count','displayed_outlier_count','omitted_outlier_count','lower_outlier_count','upper_outlier_count','displayed_lower_outliers','displayed_upper_outliers']}});choices.append(choice)
            else:
                grid=record.pop('raw_grid');density=record.pop('raw_density');median=record.pop('raw_median')
                if c.kind=='kde':
                    for x,y in zip(grid,density):
                        data.append({'x':float((x-origin)/factor),'value':float(y/density_factor),'label':float((x-origin)/factor),'measurement_text':str(x),'measurement_status':_number(x)[1],
                                     'density_text':str(y),'density_status':_number(y)[1],'value_text':str(y),'value_status':_number(y)[1],'group':record['label'],'group_key':record['group_key'],'group_value':record['group_value'],'count':record['count']});choices.append(choice)
                else:
                    data.append({**common,'median':float((median-origin)/factor),'median_text':str(median),'density':[[float((x-origin)/factor),float(y/density_factor)] for x,y in zip(grid,density)]});choices.append(choice)
            receipts.append(record)
    valid=sum(row['n'] for row in stats)
    result.update(data=data,selections=choices,x_axis_type='value' if c.kind=='kde' else 'category',group_axis_type=source.axis,time_zone=source.zone,approximate=approximate or c.kind!='box',
                  distribution_summary={'kind':c.kind,'source_rows':result['source_rows'],'valid_rows':valid,'excluded_rows':result['source_rows']-valid,'measurement_origin_text':str(origin),
                                        'measurement_coordinate_scale':float(factor),'density_coordinate_scale':float(density_factor),'groups':receipts,'quantile_method':'tdigest_approximate' if approximate else 'type7_exact',
                                        'approximate':approximate or c.kind!='box','quantiles_approximate':approximate,'algorithm':'Tukey1.5IQR; bounded even ranks across all outliers' if c.kind=='box' else '128-bin weighted Gaussian approximation; automatic bandwidth 1.06 sample_SD N^(-1/5), no absolute floor',
                                        'selection_scope':'Original group only; density and summary coordinates are derived. Source-group selection includes excluded measurements.',
                                        'projection_warning':'Measurements use finite Float64 projections; displayed coordinates are affine engineering units, raw numeric text/status retained. Fine source distinctions may merge.'})
    if c.kind=='kde':result.update(x_label=c.y,y_label='Density (inverse measurement units)')
    result['note']+=' · Full finite-measurement group counts before bounded rendering · '+('Tukey1.5IQR; exact full/per-tail outlier counts; at most50 deterministic rank points preserving both extremes' if c.kind=='box' else '128-bin Gaussian approximation; per-group probability normalization and measurement-unit bandwidth; no absolute floor')+' · '+('Approximate t-digest quartiles' if approximate else 'Exact type7 quartiles')
    return result
