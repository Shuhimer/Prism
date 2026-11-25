"""Bounded individual records with explicit sampling and typed coordinates."""
from fastapi import HTTPException
from ... import engine as e
from ...charts import selection, range_condition


def run(source,result):
    c=source.config
    dimensions=c.dimensions if c.kind in {'parallel','scatter_matrix'} else [c.x,c.y]
    fields=','.join(f'{source.coordinate(name)} AS v{i}' for i,name in enumerate(dimensions))
    predicates=' AND '.join(f'{source.coordinate(name)} IS NOT NULL' for name in dimensions)
    fields+=f',{e.category(c.group)} AS "group"' if c.group else ",'All' AS \"group\""
    fields+=f',abs({e.finite(c.size)}) AS size' if c.size else ',1.0 AS size'
    base=f'SELECT {fields} FROM ({source.sql}) WHERE {predicates}'
    if c.kind=='geo':
        invalid=source.rows(f'SELECT count(*) AS n FROM ({base}) WHERE v0 NOT BETWEEN -180 AND 180 OR v1 NOT BETWEEN -90 AND 90')[0]['n']
        if invalid:raise HTTPException(422,'Longitude must be -180..180 and latitude -90..90.')
    from .point_budget import budget, overflow, note
    cap=budget(c,1000 if c.kind in {'parallel','scatter_matrix'} else 5000)
    rows=source.rows(f'SELECT * FROM ({base}) LIMIT {cap+1}')
    if len(rows)>cap:
        overflow(c,cap)
        rows=source.rows(f'SELECT * FROM ({base}) USING SAMPLE reservoir({cap} ROWS) REPEATABLE(42)');result['truncated']=True
    if not rows:raise HTTPException(422,'No complete finite coordinate rows.')
    result['dimensions']=[{'name':name,'type':'time' if e.temporal(source.columns[name]) else 'value','time_zone':'UTC' if source.columns[name]=='DATE' else c.time_zone} for name in dimensions]
    result['data']=[{'x':row['v0'],'y':row['v1'],'values':[row[f'v{i}'] for i in range(len(dimensions))],'group':row['group'],'size':1 if row['size'] is None else row['size']} for row in rows]
    if c.include_selections:
        result['selections']=[selection(' · '.join(f'{name}: {source.format_value(name,row[f"v{i}"])}' for i,name in enumerate(dimensions)),*[range_condition(name,row[f'v{i}'],row[f'v{i}']) for i,name in enumerate(dimensions)]) for row in rows]
    result.update(x_axis_type=result['dimensions'][0]['type'],y_axis_type=result['dimensions'][1]['type'],time_zone=result['dimensions'][0]['time_zone'],y_time_zone=result['dimensions'][1]['time_zone'])
    result.update(point_mode=c.point_mode,displayed_rows=len(rows))
    result['note']+=' · '+note(c,len(rows),result['truncated'])
    return result
