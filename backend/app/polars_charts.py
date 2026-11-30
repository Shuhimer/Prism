"""LazyFrame chart plans: filtering and grouping happen before bounded collection."""
import math
import sys
import numpy as np
from fastapi import HTTPException
from . import engine as sql, storage, polars_engine as p
from .charts import range_condition, selection, value_condition, display_categories, axis_type, axis_selection, finish_axes
pl=p.pl


def context(identifier,config):
    profile=storage.chart_profile(identifier);columns={col['name']:col['dtype'] for col in profile['columns']}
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
    if config.kind=='box':
        from .features.visualization.service import prepare as shared_box
        result=shared_box(identifier,config)
        result['execution_receipt']={'entrypoint':'polars','engine':'duckdb','reason':'Shared full-source box quantile/tail contract'}
        return result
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
        numeric_measure=config.y in numeric
        expressions=[aggregate.alias('value'),pl.len().alias('__rows'),value.count().alias('__n')]
        if numeric_measure:
            expressions.extend([value.abs().max().alias('__absmax'),value.abs().filter(value!=0).min().alias('__absmin'),value.min().alias('__minimum'),value.max().alias('__maximum')])
        else:expressions.extend(pl.lit(0.).alias(name) for name in ['__absmax','__absmin','__minimum','__maximum'])
        if numeric_measure and config.aggregation=='median':
            expressions.extend([value.quantile(.5,interpolation='lower').alias('__median_lower'),value.quantile(.5,interpolation='higher').alias('__median_upper')])
        grouped=prepared.group_by(names).agg(*expressions)
        visible=pl.col('label').is_not_null() if continuous else pl.lit(True)
        additive=config.aggregation in {'sum','count'}
        grouped=grouped.with_columns(
            pl.col('__rows').sum().alias('__source_rows'),visible.sum().alias('__groups') if continuous else pl.len().alias('__groups'),
            pl.when(visible).then(pl.col('__rows')).otherwise(0).sum().alias('__coordinate_rows'),
            pl.when(visible).then(pl.col('__n')).otherwise(0).sum().alias('__full_n'),
            (pl.col('value')<0).any().alias('__negative'),pl.col('__absmax').max().alias('__global_absmax'),pl.col('__absmin').min().alias('__global_absmin'),
            pl.col('__minimum').min().alias('__global_min'),pl.col('__maximum').max().alias('__global_max'),
            (pl.when(visible).then(pl.col('value')).otherwise(0).sum() if additive else pl.lit(None)).alias('__full_value'))
        limit=20 if config.kind=='radar' else 200
        if continuous:grouped=grouped.filter(pl.col('label').is_not_null())
        data=p.rows(grouped.sort(names).limit(limit+1))
        count=data[0]['__source_rows'] if data else 0
        if not data:
            result['source_rows']=int(p.collect(frame.select(pl.len())).item())
            return empty(result,config)
        info=data[0];risks=[]
        if info['__groups']>limit:risks.append('category_overflow_receipt')
        if any(row['value'] is None and row['__n']>0 for row in data):risks.append('nonfinite_aggregate')
        if additive and info['__full_value'] is None and info['__full_n']>0:risks.append('nonfinite_full_mass')
        if numeric_measure and config.aggregation in {'min','max','median'}:
            dtype=columns[config.y].upper()
            magnitude=info['__global_absmax'] or 0.
            if 'DECIMAL' in dtype or 'HUGEINT' in dtype or 'INT' in dtype and magnitude>=2**53:
                risks.append('native_order_statistic_precision')
            if config.aggregation=='median':
                from decimal import Decimal,localcontext
                with localcontext() as decimal_context:
                    decimal_context.prec=1600
                    for row in data:
                        if row['value'] is None or abs(row['value'])>=sys.float_info.min or row['__median_lower'] is None:continue
                        midpoint=(Decimal.from_float(float(row['__median_lower']))+Decimal.from_float(float(row['__median_upper'])))/2
                        rounded=float(midpoint)
                        if row['value']!=rounded or (midpoint!=0 and rounded==0):
                            risks.append('subnormal_median_resolution');break
        if numeric_measure and config.aggregation in {'sum','mean'}:
            magnitude=info['__global_absmax'] or 0.;smallest=info['__global_absmin'] or magnitude or 1.
            bound=magnitude*info['__full_n']
            dtype=columns[config.y].upper()
            if config.aggregation=='mean' and any(row['value']==0 and row['__absmin'] is not None and 0<row['__absmin']<sys.float_info.min for row in data):
                risks.append('subnormal_mean_resolution')
            if 'DECIMAL' in dtype or 'HUGEINT' in dtype:risks.append('native_precision')
            if bound>=2**53:risks.append('integer_or_float_accumulation_precision')
            if info['__global_min'] is not None and info['__global_max'] is not None and info['__global_min']<0<info['__global_max'] and magnitude/smallest>2**40:risks.append('cancellation_dynamic_range')
            if 'INT' in dtype:
                bits=128 if '128' in dtype or 'HUGE' in dtype else 64 if '64' in dtype or 'BIG' in dtype else 32 if '32' in dtype or dtype in {'INT','INTEGER','UINTEGER'} else 16 if '16' in dtype or 'SMALL' in dtype else 8
                capacity=2**bits-1 if dtype.startswith('U') else 2**(bits-1)-1
                if bound>capacity:risks.append('fixed_width_sum_capacity')
        if risks:
            from .sql_charts import prepare as stable_aggregate
            value=stable_aggregate(identifier,config)
            value['execution_receipt']={'entrypoint':'polars','engine':value.get('engine','duckdb'),'reason':'Stable aggregate fallback','risks':list(dict.fromkeys(risks))}
            return value
        if config.kind in {'pie','donut','treemap','funnel','radar'} and info['__negative']:raise HTTPException(422,'This chart requires non-negative aggregate values.')
        from decimal import Decimal
        from .features.visualization.numeric_aggregates import fields
        details=[]
        for index,row in enumerate(data[:limit]):
            number=row['value'];raw=Decimal.from_float(float(number)) if isinstance(number,float) else Decimal(number) if number is not None else None
            details.append({'index':index,**{name:row[name] for name in names},'source_count':row['__rows'],'contributing_count':row['__n'],'excluded_count':row['__rows']-row['__n'],**fields(raw)})
        total=info['__full_value'];total=Decimal.from_float(float(total)) if isinstance(total,float) else Decimal(total) if total is not None else None
        receipt={'method':config.aggregation,'source_rows':count,'coordinate_rows':info['__coordinate_rows'],'excluded_coordinate_rows':count-info['__coordinate_rows'],'contributing_rows':info['__full_n'],'excluded_rows':count-info['__full_n'],
            'full_groups':info['__groups'],'displayed_groups':len(data),'omitted_groups':0,'display_limit':limit,'overflow_policy':'complete_bounded_groups','denominator_scope':'full_filtered_groups' if additive else 'not_applicable_to_nonadditive','additive_mass':additive,
            **fields(total,'full_value'),**fields(total,'displayed_value'),**fields(Decimal(0) if additive else None,'omitted_value'),'groups':details,
            'numeric_policy':'Native Polars finite-coordinate aggregation. Explicit stable SQL fallback for capacity, precision, nonfinite results or category omission; no source sampling.'}
        for row in data:
            for key in list(row):
                if key.startswith('__'):row.pop(key)
        result.update(source_rows=count,data=data[:limit],truncated=False,aggregation=receipt,note='Polars streaming · full finite contributions and explicit aggregate accounting')
        if config.include_selections:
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
                bounded=p.collect(points.limit(cap+1))
                if bounded.height>cap:
                    overflow(config,cap)
                    del bounded
                    data=p.rows(points.with_row_index('__row').with_columns(pl.col('__row').hash(seed=42).alias('__hash')).bottom_k(cap,by='__hash').drop('__row','__hash'))
                    result['truncated']=True
                else:
                    data=[p.clean(row) for row in bounded.iter_rows(named=True)]
            result.update(data=data,point_mode=config.point_mode,displayed_rows=len(data),note='Polars streaming · '+note(config,len(data),result['truncated']))
            if config.include_selections:
                result['selections']=[selection(f'{config.x}={row["x"]:g}, {config.y}={row["y"]:g}',range_condition(config.x,row['x'],row['x']),range_condition(config.y,row['y'],row['y'])) for row in data]
        elif config.kind=='histogram':
            bounds=p.rows(frame.select(measure.min().alias('lo'),measure.max().alias('hi')))[0]
            low,high=bounds['lo'],bounds['hi']
            if low is None: raise HTTPException(422,'유효한 수치가 없습니다.')
            from .features.visualization.finite_edges import finite_edges,histogram_result
            edges=finite_edges(low,high,config.bins)
            bucket=pl.lit(len(edges)-2)
            for i in reversed(range(len(edges)-2)):bucket=pl.when(pl.col('v')<edges[i+1]).then(pl.lit(i)).otherwise(bucket)
            data=p.rows(frame.select(measure.alias('v')).filter(pl.col('v').is_not_null()).with_columns(bucket.alias('bucket')).group_by('bucket').agg(pl.len().alias('count')))
            histogram_result(result,config.y,edges,{row['bucket']:row['count'] for row in data},config.bins)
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
