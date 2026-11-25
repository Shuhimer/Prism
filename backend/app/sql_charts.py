"""All visual aggregates run in DuckDB. Only bounded results leave the engine."""
import numpy as np
from fastapi import HTTPException
from . import engine as e
from .charts import ChartConfig, range_condition, selection, value_condition, display_categories, axis_type, axis_selection, finish_axes


from .features.visualization.context import context


from .features.datasets.point_samples import cached

@cached('duckdb')
def prepare(identifier: str, config: ChartConfig):
    profile,columns,sql=context(identifier,config)
    from .features.visualization.contracts import validate, extended
    validate(config,columns)
    if config.kind=='box':
        from .features.visualization.service import prepare as shared_box
        result=shared_box(identifier,config)
        result['execution_receipt']={'entrypoint':'duckdb','engine':'duckdb','reason':'Shared full-source box quantile/tail contract'}
        return result
    if extended(config,columns):
        from .features.visualization.service import prepare
        return prepare(identifier,config)
    with e.session() as connection:
        filtered=bool(config.cross_filters or config.related_filters or (config.filter_column and config.filter_value))
        count=int(connection.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]) if filtered else profile['rows']
        result={'kind':config.kind,'source_rows':count,'total_rows':profile['rows'],'truncated':False,'selections':[],'note':'','engine':'duckdb'}
        if count==0:
            if config.cross_filters or config.related_filters: return {**result,'data':[],'empty':True,'note':'선택한 조건에 맞는 데이터가 없습니다.'}
            raise HTTPException(422,'필터 조건에 맞는 데이터가 없습니다.')
        result['x_axis_type']=axis_type(config,columns)
        numeric=[col for col,dtype in columns.items() if e.numeric(dtype)]
        if config.kind=='heatmap':
            labels=numeric[:20]
            if len(labels)<2: raise HTTPException(422,'상관 히트맵에는 수치형 열이 2개 이상 필요합니다.')
            terms=[f'corr({e.finite(a)},{e.finite(b)}) AS c{i}_{j}' for i,a in enumerate(labels) for j,b in enumerate(labels) if j>=i]
            correlations=e.rows(connection,f'SELECT {",".join(terms)} FROM ({sql})')[0]
            data=[]
            for i in range(len(labels)):
                for j in range(len(labels)):
                    value=correlations[f'c{min(i,j)}_{max(i,j)}']
                    data.append([i,j,None if value is None else round(value,4)])
            return {**result,'labels':labels,'data':data,'truncated':len(numeric)>20,'note':'전체 행의 Pearson 상관계수 · 최대 20개 수치형 열 · 서버 집계'}
        count_category=config.aggregation=='count' and config.kind not in {'scatter','bubble','histogram','box'} and config.y in columns
        if config.y not in numeric and not count_category: raise HTTPException(422,'Y 값에는 수치형 열을 선택해 주세요.')
        measure=e.finite(config.y) if config.y in numeric else e.ident(config.y)
        if config.kind in {'scatter','bubble'}:
            if config.x not in columns or not (e.numeric(columns[config.x]) or e.temporal(columns[config.x])): raise HTTPException(422,'산점도의 X축에는 수치형 또는 날짜·시간 열을 선택해 주세요.')
            size=f'abs({e.finite(config.size)})' if config.size in numeric else '1'
            group=e.category(config.group) if config.group in columns else "'전체'"
            points=f'SELECT {e.coordinate(config.x,columns[config.x])} AS x,{measure} AS y,{size} AS size,{group} AS "group" FROM ({sql}) WHERE {e.coordinate(config.x,columns[config.x])} IS NOT NULL AND {measure} IS NOT NULL'
            from .features.visualization.point_budget import budget, overflow, note
            cap=budget(config)
            data=e.rows(connection,f'SELECT * FROM ({points}) LIMIT {cap+1}')
            if len(data)>cap:
                overflow(config,cap)
                data=e.rows(connection,f'SELECT * FROM ({points}) USING SAMPLE reservoir({cap} ROWS) REPEATABLE(42)')
                result['truncated']=True
            result.update(data=data,point_mode=config.point_mode,displayed_rows=len(data),note=note(config,len(data),result['truncated']))
            if config.include_selections:
                result['selections']=[selection(f'{config.x}={row["x"]:g}, {config.y}={row["y"]:g}',range_condition(config.x,row['x'],row['x']),range_condition(config.y,row['y'],row['y'])) for row in data]
        elif config.kind=='histogram':
            bounds=e.rows(connection,f'SELECT min({measure}) AS lo,max({measure}) AS hi FROM ({sql})')[0]
            low,high=bounds['lo'],bounds['hi']
            if low is None: raise HTTPException(422,'유효한 수치가 없습니다.')
            from .features.visualization.finite_edges import finite_edges,sql_bucket,histogram_result
            edges=finite_edges(low,high,config.bins)
            bucket=sql_bucket('v',edges,e.literal)
            counts=e.rows(connection,f'SELECT {bucket} AS bucket,count(*) AS count FROM (SELECT {measure} AS v FROM ({sql})) WHERE v IS NOT NULL GROUP BY bucket')
            histogram_result(result,config.y,edges,{row['bucket']:row['count'] for row in counts},config.bins)
        elif config.kind=='box':
            label=e.category(config.x) if config.x in columns else "'전체'"
            base=f'SELECT {label} AS label,{measure} AS v FROM ({sql}) WHERE {measure} IS NOT NULL'
            approximate=count>100_000
            quantile='approx_quantile' if approximate else 'quantile_cont'
            stats=e.rows(connection,f'SELECT label,{quantile}(v,0.25) AS q1,{quantile}(v,0.5) AS med,{quantile}(v,0.75) AS q3,count(*) AS count FROM ({base}) GROUP BY label ORDER BY label LIMIT 61')
            result['truncated']=len(stats)>60
            stats=stats[:60]
            if not stats: raise HTTPException(422,'유효한 수치가 없습니다.')
            values=','.join('('+','.join(e.literal(row[key]) for key in ['label','q1','med','q3'])+')' for row in stats)
            join=f'FROM ({base}) b JOIN (VALUES {values}) s(label,q1,med,q3) ON b.label IS NOT DISTINCT FROM s.label'
            whiskers=e.rows(connection,f'SELECT b.label,min(CASE WHEN v>=q1-1.5*(q3-q1) THEN v END) AS lo,max(CASE WHEN v<=q3+1.5*(q3-q1) THEN v END) AS hi {join} GROUP BY b.label')
            limits={row['label']:row for row in whiskers}
            outliers=e.rows(connection,f'SELECT b.label,v {join} WHERE v<q1-1.5*(q3-q1) OR v>q3+1.5*(q3-q1) QUALIFY row_number() OVER (PARTITION BY b.label ORDER BY v)<=50')
            by_group={}
            for row in outliers: by_group.setdefault(row['label'],[]).append(row['v'])
            result['data']=[{'label':row['label'],'values':[limits[row['label']]['lo'],row['q1'],row['med'],row['q3'],limits[row['label']]['hi']],'count':row['count'],'outliers':by_group.get(row['label'],[])} for row in stats]
            if config.x in columns: result['selections']=[selection(f'{config.x}: {row["label"]}',axis_selection(config,row['label'],result['x_axis_type'])) for row in stats]
            result['note']='Tukey 1.5×IQR · 최대 60그룹, 이상치 그룹당 50개 · '+('근사 분위수(t-digest), 전체 행 집계' if approximate else '정확 분위수, 서버 집계')
            result['approximate']=approximate
        else:
            if config.x not in columns:raise HTTPException(422,'Select an X column.')
            from .features.visualization.source import Source
            from .features.visualization.numeric_aggregates import collect,number
            source=Source(connection,sql,columns,config);source.axis=result['x_axis_type']
            keys=[('label',source.x())]
            if config.kind=='stacked':keys.append(('group',e.category(config.group)))
            rows,receipt=collect(source,keys,[('value',config.y,config.aggregation)],20 if config.kind=='radar' else 200,partial=True,nonnegative=config.kind in {'pie','donut','treemap','funnel','radar'})
            data=[]
            for row in rows:
                value,status,text=number(row['_values']['value']['value'])
                datum={'label':row['label'],'value':value}
                if config.kind=='stacked':datum['group']=row['group']
                if status!='finite':datum.update(value_status=status,value_text=text,raw_value=value,source_count=row['source_count'],contributing_count=row['_values']['value']['contributing_count'],excluded_count=row['source_count']-row['_values']['value']['contributing_count'])
                data.append(datum)
            receipt.update(coordinate_rows=receipt['source_rows'],excluded_coordinate_rows=count-receipt['source_rows'],source_rows=count,excluded_rows=count-receipt['contributing_rows'])
            result.update(data=data,aggregation=receipt,truncated=receipt['omitted_groups']>0,note='Full filtered aggregate population; bounded category prefix with explicit source/contribution/omission receipts; no hidden source sample.')
            if config.include_selections:
                result['selections']=[selection(f'{config.x}: {row["label"]}'+(f' · {config.group}: {row["group"]}' if config.kind=='stacked' else ''),axis_selection(config,row['label'],result['x_axis_type']),*([value_condition(config.group,row['group'])] if config.kind=='stacked' else [])) for row in result['data']]
        if not result.get('data'): raise HTTPException(422,'차트로 표시할 유효 데이터가 없습니다.')
        return finish_axes(result,config)
