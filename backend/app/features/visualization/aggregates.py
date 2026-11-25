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
    from .numeric_aggregates import collect,number,fields
    from decimal import Decimal,localcontext
    keys=[('x',source.x()),('x_end',source.x_end())]+([('group',e.category(group))] if group else [])
    specs=[(f'm{i}',name,c.aggregation) for i,name in enumerate(measures)]
    if c.kind=='combo':specs.append(('secondary',c.secondary_y,c.aggregation))
    if c.kind=='bullet':specs.append(('target',c.target,c.aggregation))
    if c.kind=='interval':
        invalid=source.rows(f'SELECT count(*) AS n FROM ({source.sql}) WHERE {e.finite(c.lower)}>{e.finite(c.upper)}')[0]['n']
        if invalid:raise HTTPException(422,'Interval lower bounds must not exceed upper bounds.')
        specs.extend([('lower',c.lower,'min'),('upper',c.upper,'max')])
    rows,receipt=collect(source,keys,specs,1000 if c.kind=='calendar' else 500,nonnegative=c.kind in {'percent_stacked','pareto','pie','donut','treemap','funnel','radar'})
    if c.sort_by=='value' and source.axis=='category' or c.kind=='pareto':
        rows.sort(key=lambda row:row['_values']['m0']['value'] or Decimal(0),reverse=c.kind=='pareto' or c.sort_desc)
    elif c.sort_desc and source.axis=='category':rows.reverse()
    if group and len({row['group'] for row in rows})>30:raise HTTPException(422,'At most30 series are supported; filter groups.')
    data=[];choices=[];weights=[];details=[]
    for row in rows:
        for i,name in enumerate(measures):
            raw=row['_values'][f'm{i}']['value'];value,status,text=number(raw)
            datum={'x':row['x'],'x_end':row['x_end'],'label':row['x'],'value':value,'group':name if c.measures else row.get('group',name)}
            datum.update(value_status=status,value_text=text,raw_value=value,source_count=row['source_count'],contributing_count=row['_values'][f'm{i}']['contributing_count'],excluded_count=row['source_count']-row['_values'][f'm{i}']['contributing_count'])
            for key in ['lower','upper','secondary','target']:
                if key in row['_values']:datum.update(fields(row['_values'][key]['value'],key))
            if c.kind=='interval' and (datum['lower'] is None or datum['upper'] is None):continue
            details.append({'index':len(data),'x':row['x'],'group':datum['group'],'measure':name,'source_count':datum['source_count'],'contributing_count':datum['contributing_count'],'excluded_count':datum['excluded_count'],**fields(raw)})
            data.append(datum);weights.append(raw)
            if c.include_selections:
                choices.append(selection(source.label(row)+(f' · {row["group"]}' if group else ''),source.choice(row),*([value_condition(group,row['group'])] if group else [])))
    receipt['groups']=details;receipt['displayed_rows']=len(data)
    receipt.update(coordinate_rows=receipt['source_rows'],excluded_coordinate_rows=result['source_rows']-receipt['source_rows'],source_rows=result['source_rows'],excluded_rows=result['source_rows']-receipt['contributing_rows'])
    result.update(data=data,selections=choices,aggregation=receipt,x_axis_type=source.axis,time_zone=source.zone,time_unit=source.unit)
    with localcontext() as context:
        context.prec=1600
        if c.kind=='percent_stacked':
            totals={}
            for row,weight in zip(data,weights):totals[row['x']]=totals.get(row['x'],Decimal(0))+(weight or Decimal(0))
            for row,weight in zip(data,weights):
                row.update(fields(weight,'raw_value'))
                total=totals[row['x']]
                percent=Decimal(100)*(weight/total) if weight is not None and total else None
                row.update(fields(percent));row['percentage_status']='computed' if percent is not None else 'unavailable_zero_total'
            receipt['denominator_scope']='full_filtered_x_group';receipt['units']='percent'
        if c.kind=='pareto':
            total=sum((v or Decimal(0) for v in weights),Decimal(0));running=Decimal(0)
            for row,weight in zip(data,weights):
                running+=weight or Decimal(0)
                row.update(fields(Decimal(100)*(running/total) if total else None,'cumulative'))
            receipt['denominator_scope']='full_filtered_groups'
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
    from .numeric_aggregates import collect,number,fields
    from decimal import Decimal,localcontext
    grouped,receipt=collect(source,[(f'd{i}',e.category(name)) for i,name in enumerate(dimensions)],[('value',c.y,c.aggregation)],500,nonnegative=True)
    rows=[]
    with localcontext() as context:
        context.prec=1600
        total=sum((row['_values']['value']['value'] or Decimal(0) for row in grouped),Decimal(0))
    if number(total)[0] is None:raise HTTPException(422,'Hierarchy/flow total exceeds the Float64 display range. Rescale reported weights; no contribution is silently dropped or converted to zero.')
    for row in grouped:
        raw=row['_values']['value']['value'];value,status,text=number(raw)
        if raw is not None and value is None:raise HTTPException(422,'Hierarchy/flow weight is not representable. Rescale weights before plotting.')
        rows.append({**{f'd{i}':row[f'd{i}'] for i in range(len(dimensions))},'value':value,'value_text':text,'value_status':status})
    receipt.update(coordinate_rows=receipt['source_rows'],excluded_coordinate_rows=result['source_rows']-receipt['source_rows'],source_rows=result['source_rows'],excluded_rows=result['source_rows']-receipt['contributing_rows'])
    result['aggregation']=receipt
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
        if c.include_selections:
            result['selections']=[selection(f'{r["d0"]} → {r["d1"]}',value_condition(c.x,r['d0']),value_condition(c.group,r['d1'])) for r in rows]
    else:
        tree=[]
        for row in rows:
            children=tree;conditions=[]
            for i,name in enumerate(dimensions):
                if c.include_selections:
                    conditions.append(value_condition(name,row[f'd{i}']))
                label=token(row[f'd{i}'])
                node=next((n for n in children if n['name']==label),None)
                if node is None:
                    node={'name':label,'value':0,'children':[]}
                    if c.include_selections:
                        node['linkedSelection']=selection(' / '.join(str(row[f'd{j}']) for j in range(i+1)),*conditions)
                    children.append(node)
                node['value']+=row['value'] or 0;children=node['children']
        result['data']=tree
    return result
