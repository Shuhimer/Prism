"""Series, interval, hierarchical and matrix aggregates. No raw-row materialization."""
import json
from fastapi import HTTPException
from ... import engine as e
from ...charts import selection, value_condition


def run(source,result):
    c=source.config
    if c.kind in {'sunburst','sankey'}:return hierarchy(source,result)
    group=c.group if c.kind in {'stacked','grouped','percent_stacked','stacked_area','multi_line','line','area','matrix_heatmap'} else ''
    if c.kind in {'line','area'} and c.series_mode!='group':group=''
    measures=list(dict.fromkeys([c.y,*c.measures])) if c.measures else [c.y]
    keys=f'{source.x()} AS x,{source.x_end()} AS x_end'+(f',{e.category(group)} AS "group"' if group else '')
    metrics=','.join(f'{source.measure(name)} AS m{i}' for i,name in enumerate(measures))
    if c.kind=='combo':metrics+=f',{source.measure(c.secondary_y)} AS secondary'
    if c.kind=='interval':metrics+=f',min({e.finite(c.lower)}) AS lower,max({e.finite(c.upper)}) AS upper'
    if c.kind=='bullet':metrics+=f',{source.measure(c.target)} AS target'
    if c.kind=='interval':
        invalid=source.rows(f'SELECT count(*) AS n FROM ({source.sql}) WHERE {e.finite(c.lower)}>{e.finite(c.upper)}')[0]['n']
        if invalid:raise HTTPException(422,'Interval lower bounds must not exceed upper bounds.')
    nkeys=3 if group else 2
    where=f'WHERE {source.x()} IS NOT NULL' if source.axis!='category' else ''
    order='m0' if c.sort_by=='value' and source.axis=='category' or c.kind=='pareto' else 'x'
    direction='DESC' if c.kind=='pareto' or c.sort_desc and source.axis=='category' else 'ASC'
    rows=source.bounded(f'SELECT {keys},{metrics} FROM ({source.sql}) {where} GROUP BY {",".join(str(i+1) for i in range(nkeys))} ORDER BY {order} {direction}'+(',"group"' if group else ''),1000 if c.kind=='calendar' else 500)
    if not rows:raise HTTPException(422,'No valid coordinates or observations for this chart.')
    nonnegative=c.kind in {'percent_stacked','pareto','pie','donut','treemap','funnel','radar'}
    if nonnegative and any((row[f'm{i}'] or 0)<0 for row in rows for i in range(len(measures))):raise HTTPException(422,'This chart requires non-negative values.')
    if group and len({row['group'] for row in rows})>30:raise HTTPException(422,'At most 30 series are supported; filter or regroup the data.')
    data=[];choices=[]
    for row in rows:
        for i,name in enumerate(measures):
            datum={'x':row['x'],'x_end':row['x_end'],'label':row['x'],'value':row[f'm{i}'],'group':name if c.measures else row.get('group',name)}
            datum.update({key:row[key] for key in ['lower','upper','secondary','target'] if key in row})
            if c.kind=='interval' and (datum['lower'] is None or datum['upper'] is None):continue
            data.append(datum)
            choices.append(selection(source.label(row)+(f' · {row["group"]}' if group else ''),source.choice(row),*([value_condition(group,row['group'])] if group else [])))
    result.update(data=data,selections=choices,x_axis_type=source.axis,time_zone=source.zone,time_unit=source.unit)
    if c.kind=='percent_stacked':
        totals={}
        for row in data:totals[row['x']]=totals.get(row['x'],0)+(row['value'] or 0)
        for row in data:row['raw_value']=row['value'];row['value']=100*row['value']/totals[row['x']] if totals[row['x']] and row['value'] is not None else None
    if c.kind=='pareto':
        total=sum(row['value'] or 0 for row in data);running=0
        for row in data:
            running+=row['value'] or 0;row['cumulative']=100*running/total if total else None
    if c.kind=='calendar':
        from datetime import datetime
        from zoneinfo import ZoneInfo
        for row in data:row['date']=datetime.fromtimestamp(row['x']/1000,ZoneInfo(source.zone)).date().isoformat()
        years=sorted({row['date'][:4] for row in data})
        if len(years)>3:raise HTTPException(422,'Calendar supports up to three years. Add a date filter.')
        result['years']=years
    if c.kind=='interval':result['note']+=' · bounds = minimum supplied lower / maximum supplied upper per X; not an inferred confidence interval'
    return result


def hierarchy(source,result):
    c=source.config
    dimensions=[c.x,c.group] if c.kind=='sankey' else c.dimensions
    keys=','.join(f'{e.category(name)} AS d{i}' for i,name in enumerate(dimensions))
    rows=source.bounded(f'SELECT {keys},{source.measure(c.y)} AS value FROM ({source.sql}) GROUP BY {",".join(str(i+1) for i in range(len(dimensions)))} ORDER BY {",".join("d"+str(i) for i in range(len(dimensions)))}',500)
    if any((row['value'] or 0)<0 for row in rows):raise HTTPException(422,'Hierarchy and flow weights must be non-negative.')
    def token(v):return json.dumps(v,ensure_ascii=False)
    if c.kind=='sankey':
        adjacency={};degree={}
        for row in rows:
            a,b=token(row['d0']),token(row['d1'])
            adjacency.setdefault(a,set()).add(b);degree.setdefault(a,0);degree.setdefault(b,0)
        for targets in adjacency.values():
            for target in targets:degree[target]+=1
        queue=[key for key,n in degree.items() if not n];visited=0
        while queue:
            node=queue.pop();visited+=1
            for target in adjacency.get(node,[]):
                degree[target]-=1
                if not degree[target]:queue.append(target)
        if visited!=len(degree):raise HTTPException(422,'Sankey requires acyclic source→target flows; remove self-links and cycles.')
        result['nodes']=[{'name':key} for key in degree]
        result['data']=[{'source':token(r['d0']),'target':token(r['d1']),'value':r['value']} for r in rows]
        result['selections']=[selection(f'{r["d0"]} → {r["d1"]}',value_condition(c.x,r['d0']),value_condition(c.group,r['d1'])) for r in rows]
    else:
        tree=[]
        for row in rows:
            children=tree;conditions=[]
            for i,name in enumerate(dimensions):
                conditions.append(value_condition(name,row[f'd{i}']))
                label=token(row[f'd{i}'])
                node=next((n for n in children if n['name']==label),None)
                if node is None:
                    node={'name':label,'value':0,'children':[],'linkedSelection':selection(' / '.join(str(row[f'd{j}']) for j in range(i+1)),*conditions.copy())};children.append(node)
                node['value']+=row['value'] or 0;children=node['children']
        result['data']=tree
    return result
