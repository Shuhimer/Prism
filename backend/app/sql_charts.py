"""All visual aggregates run in DuckDB. Only bounded results leave the engine."""
import math
import numpy as np
from fastapi import HTTPException
from . import engine as e, storage
from .charts import ChartConfig, range_condition, selection, value_condition, display_categories, axis_type, axis_selection, finish_axes


def context(identifier, config):
    profile=storage.get(identifier)
    columns={col['name']:col['dtype'] for col in profile['columns']}
    clauses=[e.where(config.cross_filters,columns)]
    if config.filter_column and config.filter_value:
        if config.filter_column not in columns: raise HTTPException(422,'필터 열을 확인해 주세요.')
        column=e.ident(config.filter_column)
        if config.filter_op in {'gt','lt'}:
            try: value=float(config.filter_value)
            except ValueError: raise HTTPException(422,'비교 필터에는 숫자를 입력해 주세요.') from None
            if not math.isfinite(value): raise HTTPException(422,'유한한 비교값이 필요합니다.')
            if not e.numeric(columns[config.filter_column]): column=f'TRY_CAST({column} AS DOUBLE)'
            clauses.append(f'{column} {">" if config.filter_op=="gt" else "<"} {e.literal(value)}')
        elif config.filter_op=='eq': clauses.append(f'CAST({column} AS VARCHAR)={e.literal(config.filter_value)}')
        else: clauses.append(f'contains(lower(CAST({column} AS VARCHAR)),lower({e.literal(config.filter_value)}))')
    sql=f'SELECT * FROM ({e.source(identifier)}) WHERE {" AND ".join(clauses)}'
    return profile,columns,sql


def prepare(identifier: str, config: ChartConfig):
    profile,columns,sql=context(identifier,config)
    from .features.visualization.contracts import validate, extended
    validate(config,columns)
    if extended(config,columns):
        from .features.visualization.service import prepare
        return prepare(identifier,config)
    with e.session() as connection:
        filtered=bool(config.cross_filters or (config.filter_column and config.filter_value))
        count=int(connection.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]) if filtered else profile['rows']
        result={'kind':config.kind,'source_rows':count,'total_rows':profile['rows'],'truncated':False,'selections':[],'note':'','engine':'duckdb'}
        if count==0:
            if config.cross_filters: return {**result,'data':[],'empty':True,'note':'선택한 조건에 맞는 데이터가 없습니다.'}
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
            data=e.rows(connection,f'SELECT * FROM ({points}) LIMIT 5001')
            if len(data)>5000:
                data=e.rows(connection,f'SELECT * FROM ({points}) USING SAMPLE reservoir(5000 ROWS) REPEATABLE(42)')
                result['truncated']=True
            result.update(data=data,note='전체 데이터에서 유효한 수치 쌍 · 최대 5,000개 서버 표본')
            result['selections']=[selection(f'{config.x}={row["x"]:g}, {config.y}={row["y"]:g}',range_condition(config.x,row['x'],row['x']),range_condition(config.y,row['y'],row['y'])) for row in data]
        elif config.kind=='histogram':
            bounds=e.rows(connection,f'SELECT min({measure}) AS lo,max({measure}) AS hi FROM ({sql})')[0]
            low,high=bounds['lo'],bounds['hi']
            if low is None: raise HTTPException(422,'유효한 수치가 없습니다.')
            if low==high: low-=.5;high+=.5
            edges=np.linspace(low,high,config.bins+1)
            bucket='CASE '+ ' '.join(f'WHEN v<{e.literal(float(edges[i+1]))} THEN {i}' for i in range(config.bins-1))+f' ELSE {config.bins-1} END'
            counts=e.rows(connection,f'SELECT {bucket} AS bucket,count(*) AS count FROM (SELECT {measure} AS v FROM ({sql})) WHERE v IS NOT NULL GROUP BY bucket')
            counts={row['bucket']:row['count'] for row in counts}
            result['data']=[{'label':f'{edges[i]:.3g}–{edges[i+1]:.3g}','value':counts.get(i,0)} for i in range(config.bins)]
            result['selections']=[selection(f'{config.y}: {edges[i]:.6g}–{edges[i+1]:.6g}',range_condition(config.y,edges[i],edges[i+1],i==config.bins-1)) for i in range(config.bins)]
            result['note']='전체 유효 수치의 구간별 빈도 · 서버 집계'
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
            if config.x not in columns: raise HTTPException(422,'X축 열을 선택해 주세요.')
            continuous=result['x_axis_type']!='category'
            key=e.coordinate(config.x,columns[config.x]) if continuous else e.category(config.x)
            if continuous: sql=f'SELECT * FROM ({sql}) WHERE {key} IS NOT NULL'
            keys=[f'{key} AS label'];groups=['label']
            if config.kind=='stacked':
                if config.group not in columns: raise HTTPException(422,'누적 막대의 그룹 열을 선택해 주세요.')
                keys.append(f'{e.category(config.group)} AS "group"');groups.append('"group"')
            aggregation={'sum':'sum','mean':'avg','count':'count','median':'median','min':'min','max':'max'}[config.aggregation]
            value=f'{aggregation}({measure})'
            if config.aggregation=='sum': value=f'coalesce({value},0)'
            grouped=f'SELECT {",".join(keys)},{value} AS value FROM ({sql}) GROUP BY {",".join(groups)}'
            limit=20 if config.kind=='radar' else 200
            negative='bool_or(value<0) OVER ()' if config.kind in {'pie','donut','treemap','funnel','radar'} else 'FALSE'
            data=e.rows(connection,f'SELECT *,{negative} AS _negative FROM ({grouped}) ORDER BY {",".join(groups)} LIMIT {limit+1}')
            if config.kind in {'pie','donut','treemap','funnel','radar'} and data and data[0]['_negative']: raise HTTPException(422,'이 차트에는 음수 집계 결과를 사용할 수 없습니다.')
            for row in data: row.pop('_negative',None)
            result.update(data=data[:limit],truncated=len(data)>limit,note=f'전체 행을 서버 집계 · 분류 이름순 최대 {limit}개 조합 표시')
            result['selections']=[selection(f'{config.x}: {row["label"]}'+(f' · {config.group}: {row["group"]}' if config.kind=='stacked' else ''),axis_selection(config,row['label'],result['x_axis_type']),*([value_condition(config.group,row['group'])] if config.kind=='stacked' else [])) for row in result['data']]
        if not result.get('data'): raise HTTPException(422,'차트로 표시할 유효 데이터가 없습니다.')
        return finish_axes(result,config)
