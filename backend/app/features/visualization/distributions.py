"""Bounded density estimates and binned point density over full filtered populations."""
import math
import numpy as np
from fastapi import HTTPException
from ... import engine as e
from ...charts import selection, range_condition, value_condition


def density2d(source,result):
    c=source.config;x=source.coordinate(c.x);y=source.coordinate(c.y)
    base=f'SELECT {x} AS x,{y} AS y FROM ({source.sql}) WHERE {x} IS NOT NULL AND {y} IS NOT NULL'
    bounds=source.rows(f'SELECT min(x) AS xmin,max(x) AS xmax,min(y) AS ymin,max(y) AS ymax FROM ({base})')[0]
    if bounds['xmin'] is None:raise HTTPException(422,'No finite coordinate pairs.')
    edges=[]
    for axis in ['x','y']:
        lo,hi=bounds[axis+'min'],bounds[axis+'max']
        if lo==hi:lo-=.5;hi+=.5
        if not math.isfinite(hi-lo):raise HTTPException(422,'Coordinate range is too large.')
        edges.append(np.linspace(lo,hi,c.bins+1))
    xb,yb=edges
    bucket=lambda name,values:f'least({c.bins-1},greatest(0,CAST(floor(({name}-({e.literal(float(values[0]))}))/{e.literal(float(values[-1]-values[0]))}*{c.bins}) AS INTEGER)))'
    rows=source.rows(f'SELECT {bucket("x",xb)} AS ix,{bucket("y",yb)} AS iy,count(*) AS value FROM ({base}) GROUP BY ix,iy ORDER BY ix,iy')
    result['data']=[];result['selections']=[]
    for row in rows:
        i,j=row['ix'],row['iy'];a,b,lo,hi=map(float,(xb[i],xb[i+1],yb[j],yb[j+1]))
        result['data'].append({'x':a,'x_end':b,'y':lo,'y_end':hi,'value':row['value']})
        result['selections'].append(selection(f'{c.x}: {source.format_value(c.x,a)}–{source.format_value(c.x,b)} · {c.y}: {source.format_value(c.y,lo)}–{source.format_value(c.y,hi)}',range_condition(c.x,a,b,i==c.bins-1),range_condition(c.y,lo,hi,j==c.bins-1)))
    result.update(x_axis_type='time' if e.temporal(source.columns[c.x]) else 'value',y_axis_type='time' if e.temporal(source.columns[c.y]) else 'value',time_zone=source.zone,y_time_zone='UTC' if source.columns[c.y]=='DATE' else c.time_zone)
    return result


def run(source,result):
    c=source.config;value=e.finite(c.y)
    grouped=c.x if c.kind in {'violin','box'} and c.x else c.group
    group=source.x() if grouped==c.x and c.x else e.category(grouped) if grouped else "'All'"
    end=source.x_end() if grouped==c.x and c.x else group
    base=f'SELECT {group} AS label,{end} AS x_end,{value} AS v FROM ({source.sql}) WHERE {value} IS NOT NULL'+(f' AND {group} IS NOT NULL' if grouped==c.x and source.axis!='category' else '')
    stats=source.bounded(f'SELECT label,x_end,count(*) AS n,min(v) AS lo,max(v) AS hi,avg(v) AS mean,stddev_samp(v) AS std,approx_quantile(v,0.25) AS q1,approx_quantile(v,0.5) AS median,approx_quantile(v,0.75) AS q3 FROM ({base}) GROUP BY label,x_end ORDER BY label',12 if c.kind!='box' else 60)
    data=[];choices=[]
    for index,row in enumerate(stats):
        predicate=f'label IS NOT DISTINCT FROM {e.literal(row["label"])}'
        cond=[source.choice({'x':row['label'],'x_end':row['x_end']})] if grouped==c.x and c.x else [value_condition(grouped,row['label'])] if grouped else []
        choice=selection(source.label({'x':row['label'],'x_end':row['x_end']}) if grouped==c.x and c.x else str(row['label']),*cond)
        lo,hi=row['lo'],row['hi'];std=row['std'] or 0
        if c.kind=='box':
            iqr=row['q3']-row['q1'];low=row['q1']-1.5*iqr;high=row['q3']+1.5*iqr
            whiskers=source.rows(f'SELECT min(v) FILTER(WHERE v>={e.literal(low)}) AS lo,max(v) FILTER(WHERE v<={e.literal(high)}) AS hi FROM ({base}) WHERE {predicate}')[0]
            outliers=source.rows(f'SELECT v FROM ({base}) WHERE {predicate} AND (v<{e.literal(low)} OR v>{e.literal(high)}) ORDER BY v LIMIT 50')
            data.append({'label':row['label'],'x':row['label'],'x_end':row['x_end'],'values':[whiskers['lo'],row['q1'],row['median'],row['q3'],whiskers['hi']],'count':row['n'],'outliers':[r['v'] for r in outliers]});choices.append(choice);continue
        if std<=0 or lo==hi:raise HTTPException(422,'Density estimation requires variation in every displayed group. Use a histogram or filter constant groups.')
        width=hi-lo
        if not math.isfinite(width):raise HTTPException(422,'Density range is too large.')
        bandwidth=c.bandwidth or max(1e-12,1.06*std*row['n']**(-.2))
        # Only fixed-size sufficient bin counts leave the database.
        counts=source.rows(f'SELECT least(127,greatest(0,CAST(floor((v-({e.literal(lo)}))/{e.literal(width)}*128) AS INTEGER))) AS bin,count(*) AS n FROM ({base}) WHERE {predicate} GROUP BY bin')
        centers=np.linspace(lo+width/256,hi-width/256,128);weights=np.zeros(128)
        for r in counts:weights[r['bin']]=r['n']
        grid=np.linspace(lo-3*bandwidth,hi+3*bandwidth,128)
        density=(np.exp(-.5*((grid[:,None]-centers[None,:])/bandwidth)**2)@weights)/(row['n']*bandwidth*np.sqrt(2*np.pi))
        if not np.all(np.isfinite(density)):raise HTTPException(422,'Density calculation overflow; rescale values.')
        if c.kind=='kde':
            for x,y in zip(grid,density):data.append({'x':float(x),'value':float(y),'label':float(x),'group':str(row['label'])});choices.append(choice)
        else:
            data.append({'label':row['label'],'x':row['label'],'x_end':row['x_end'],'count':row['n'],'median':row['median'],'density':[[float(x),float(y)] for x,y in zip(grid,density)]});choices.append(choice)
    result.update(data=data,selections=choices,x_axis_type='value' if c.kind=='kde' else 'category',group_axis_type=source.axis,time_zone=source.zone)
    if c.kind=='kde':result.update(x_label=c.y,y_label='Density')
    result['note']+=' · 128-bin Gaussian density approximation, per-group normalization' if c.kind!='box' else ' · approximate Tukey quartiles, at most 50 outliers/group'
    return result
