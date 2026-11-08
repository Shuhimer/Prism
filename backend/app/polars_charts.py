"""LazyFrame chart plans: filtering and grouping happen before bounded collection."""
import math
import numpy as np
from fastapi import HTTPException
from . import engine as sql, storage, polars_engine as p
from .charts import range_condition, selection, value_condition, display_categories, axis_type, axis_selection, finish_axes
pl=p.pl


def context(identifier,config):
    profile=storage.get(identifier);columns={col['name']:col['dtype'] for col in profile['columns']}
    frame=p.apply_filters(p.source(identifier),config.cross_filters,columns)
    if config.filter_column and config.filter_value:
        if config.filter_column not in columns: raise HTTPException(422,'필터 열을 확인해 주세요.')
        value=pl.col(config.filter_column)
        if config.filter_op in {'gt','lt'}:
            try: number=float(config.filter_value)
            except ValueError: raise HTTPException(422,'비교 필터에는 숫자를 입력해 주세요.') from None
            if not math.isfinite(number): raise HTTPException(422,'유한한 비교 값이 필요합니다.')
            if not sql.numeric(columns[config.filter_column]): value=value.cast(pl.Float64,strict=False)
            frame=frame.filter(value>number if config.filter_op=='gt' else value<number)
        elif config.filter_op=='eq': frame=frame.filter(value.cast(pl.String)==config.filter_value)
        else: frame=frame.filter(value.cast(pl.String).str.to_lowercase().str.contains(config.filter_value.lower(),literal=True))
    return profile,columns,frame


from .features.datasets.point_samples import cached

@cached('polars')
def prepare(identifier,config):
    profile,columns,frame=context(identifier,config)
    # Native timestamp membership is minted by the SQL-backed visual contracts.
    # Polars string casts use different fraction/offset formatting. Reuse the
    # existing spill-capable SQL path without parsing away ns or timezone identity.
    if any(condition.operator=='in' and sql.temporal(columns.get(condition.column,'')) for condition in config.cross_filters):
        from .sql_charts import prepare as prepare_sql
        return prepare_sql(identifier,config)
    from .features.visualization.contracts import validate, extended
    validate(config,columns)
    if extended(config,columns):
        from .features.visualization.service import prepare
        return prepare(identifier,config)
    result={'kind':config.kind,'total_rows':profile['rows'],'truncated':False,'selections':[],'note':'','engine':'polars'}
    result['x_axis_type']=axis_type(config,columns)
    numeric=[name for name,dtype in columns.items() if sql.numeric(dtype)]
    special=config.kind in {'scatter','bubble','histogram','box','heatmap'}
    count_category=config.aggregation=='count' and not special and config.y in columns
    if config.kind!='heatmap' and config.y not in numeric and not count_category: raise HTTPException(422,'Y 값에는 수치형 열을 선택해 주세요.')
    if not special:
        if config.x not in columns: raise HTTPException(422,'X축 열을 선택해 주세요.')
        continuous=result['x_axis_type']!='category'
        key=p.coordinate(config.x,columns[config.x]) if continuous else p.category(config.x)
        keys=[key.alias('label')];names=['label']
        if config.kind=='stacked':
            if config.group not in columns: raise HTTPException(422,'누적 막대의 그룹 열을 선택해 주세요.')
            keys.append(p.category(config.group).alias('group'));names.append('group')
        measure=p.finite(config.y) if config.y in numeric else pl.col(config.y)
        prepared=frame.select(*keys,measure.alias('__measure'))
        value=pl.col('__measure')
        aggregate={'sum':value.sum,'mean':value.mean,'count':value.count,'median':value.median,'min':value.min,'max':value.max}[config.aggregation]()
        grouped=prepared.group_by(names).agg(aggregate.alias('value'),pl.len().alias('__rows'))
        grouped=grouped.with_columns(pl.col('__rows').sum().alias('__source_rows'),(pl.col('value')<0).any().alias('__negative'))
        limit=20 if config.kind=='radar' else 200
        if continuous: grouped=grouped.filter(pl.col('label').is_not_null())
        data=p.rows(grouped.sort(names).limit(limit+1))
        count=data[0]['__source_rows'] if data else 0
        if config.kind in {'pie','donut','treemap','funnel','radar'} and data and data[0]['__negative']: raise HTTPException(422,'이 차트에는 음수 집계 결과를 사용할 수 없습니다.')
        for row in data:
            for key in ['__rows','__source_rows','__negative']: row.pop(key,None)
        result.update(source_rows=count,data=data[:limit],truncated=len(data)>limit,note=f'Polars streaming · 전체 행 집계 · 분류 이름순 최대 {limit}개 조합')
        native_labels=([row['label'] for row in result['data']] if continuous else p._canonical_float_selection_labels(columns[config.x],[row['label'] for row in result['data']]))
        native_groups=p._canonical_float_selection_labels(columns[config.group],[row['group'] for row in result['data']]) if config.kind=='stacked' else []
        result['selections']=[selection(f'{config.x}: {row["label"]}'+(f' · {config.group}: {row["group"]}' if config.kind=='stacked' else ''),axis_selection(config,native_labels[i],result['x_axis_type']),*([value_condition(config.group,native_groups[i])] if config.kind=='stacked' else [])) for i,row in enumerate(result['data'])]
    else:
        count=int(p.collect(frame.select(pl.len())).item()) if config.cross_filters or config.related_filters or (config.filter_column and config.filter_value) else profile['rows']
        result['source_rows']=count
        if count==0: return empty(result,config)
        if config.kind=='heatmap':
            labels=numeric[:20]
            if len(labels)<2: raise HTTPException(422,'상관 히트맵에는 수치형 열이 2개 이상 필요합니다.')
            expr=[pl.corr(p.finite(a),p.finite(b)).alias(f'c{i}_{j}') for i,a in enumerate(labels) for j,b in enumerate(labels) if j>=i]
            correlations=p.rows(frame.select(expr))[0]
            data=[]
            for i in range(len(labels)):
                for j in range(len(labels)):
                    value=correlations[f'c{min(i,j)}_{max(i,j)}'];data.append([i,j,None if value is None else round(value,4)])
            return {**result,'labels':labels,'data':data,'truncated':len(numeric)>20,'note':'Polars · 전체 행 Pearson 상관계수 · 최대 20개 수치형 열'}
        measure=p.finite(config.y)
        if config.kind in {'scatter','bubble'}:
            if config.x not in columns or not (sql.numeric(columns[config.x]) or sql.temporal(columns[config.x])): raise HTTPException(422,'산점도의 X축에는 수치형 또는 날짜·시간 열을 선택해 주세요.')
            points=frame.select(p.coordinate(config.x,columns[config.x]).alias('x'),measure.alias('y'),(p.finite(config.size).abs() if config.size in numeric else pl.lit(1)).alias('size'),(p.category(config.group) if config.group in columns else pl.lit('전체')).alias('group')).filter(pl.col('x').is_not_null() & pl.col('y').is_not_null())
            from .features.visualization.point_budget import budget, overflow, note
            cap=budget(config)
            from .features.visualization.point_sampling import complete_coordinates, indices
            if count>cap and complete_coordinates(profile,[config.x,config.y]):
                overflow(config,cap)
                chosen=indices(count,cap)
                data=p.rows(points.with_row_index('__row').filter(pl.col('__row').is_in(chosen)).drop('__row'))
                result['truncated']=True
            else:
                data=p.rows(points.limit(cap+1))
                if len(data)>cap:
                    overflow(config,cap)
                    data=p.rows(points.with_row_index('__row').with_columns(pl.col('__row').hash(seed=42).alias('__hash')).bottom_k(cap,by='__hash').drop('__row','__hash'))
                    result['truncated']=True
            result.update(data=data,point_mode=config.point_mode,displayed_rows=len(data),note='Polars streaming · '+note(config,len(data),result['truncated']))
            result['selections']=[selection(f'{config.x}={row["x"]:g}, {config.y}={row["y"]:g}',range_condition(config.x,row['x'],row['x']),range_condition(config.y,row['y'],row['y'])) for row in data]
        elif config.kind=='histogram':
            bounds=p.rows(frame.select(measure.min().alias('lo'),measure.max().alias('hi')))[0]
            low,high=bounds['lo'],bounds['hi']
            if low is None: raise HTTPException(422,'유효한 수치가 없습니다.')
            if low==high: low-=.5;high+=.5
            edges=np.linspace(low,high,config.bins+1)
            bucket=pl.lit(config.bins-1)
            for i in reversed(range(config.bins-1)): bucket=pl.when(pl.col('v')<float(edges[i+1])).then(pl.lit(i)).otherwise(bucket)
            data=p.rows(frame.select(measure.alias('v')).filter(pl.col('v').is_not_null()).with_columns(bucket.alias('bucket')).group_by('bucket').agg(pl.len().alias('count')))
            counts={row['bucket']:row['count'] for row in data}
            result['data']=[{'label':f'{edges[i]:.3g}–{edges[i+1]:.3g}','value':counts.get(i,0)} for i in range(config.bins)]
            result['selections']=[selection(f'{config.y}: {edges[i]:.6g}–{edges[i+1]:.6g}',range_condition(config.y,edges[i],edges[i+1],i==config.bins-1)) for i in range(config.bins)]
            result['note']='Polars streaming · 전체 유효 수치의 구간별 빈도'
        else:
            label=p.category(config.x) if config.x in columns else pl.lit('전체')
            base=frame.select(label.alias('label'),measure.alias('v')).filter(pl.col('v').is_not_null())
            stats=p.rows(base.group_by('label').agg(pl.col('v').quantile(.25,interpolation='linear').alias('q1'),pl.col('v').median().alias('med'),pl.col('v').quantile(.75,interpolation='linear').alias('q3'),pl.len().alias('count')).sort('label').limit(61))
            result['truncated']=len(stats)>60;stats=stats[:60]
            if not stats: raise HTTPException(422,'유효한 수치가 없습니다.')
            joined=base.join(pl.DataFrame(stats, schema_overrides={'label':pl.String}).lazy(),on='label',how='inner',nulls_equal=True)
            lower=pl.col('q1')-1.5*(pl.col('q3')-pl.col('q1'));upper=pl.col('q3')+1.5*(pl.col('q3')-pl.col('q1'))
            limits=p.rows(joined.group_by('label').agg(pl.when(pl.col('v')>=lower).then(pl.col('v')).min().alias('lo'),pl.when(pl.col('v')<=upper).then(pl.col('v')).max().alias('hi')))
            limits={row['label']:row for row in limits}
            outliers=p.rows(joined.filter((pl.col('v')<lower)|(pl.col('v')>upper)).select('label','v').sort('label','v').group_by('label',maintain_order=True).head(50))
            by_group={}
            for row in outliers: by_group.setdefault(row['label'],[]).append(row['v'])
            result['data']=[{'label':row['label'],'values':[limits[row['label']]['lo'],row['q1'],row['med'],row['q3'],limits[row['label']]['hi']],'count':row['count'],'outliers':by_group.get(row['label'],[])} for row in stats]
            if config.x in columns: result['selections']=[selection(f'{config.x}: {row["label"]}',axis_selection(config,row['label'],result['x_axis_type'])) for row in stats]
            result['note']='Polars · 정확 Tukey 1.5×IQR · 최대 60그룹, 이상치 그룹당 50개'
    if result.get('source_rows')==0: return empty(result,config)
    if not result.get('data'): raise HTTPException(422,'차트로 표시할 유효 데이터가 없습니다.')
    return finish_axes(result,config)


def empty(result,config):
    if config.cross_filters or config.related_filters: return {**result,'data':[],'selections':[],'empty':True,'note':'선택한 조건에 맞는 데이터가 없습니다.'}
    raise HTTPException(422,'필터 조건에 맞는 데이터가 없습니다.')
