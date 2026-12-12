"""Parquet-native lazy plans. Materialize bounded results, never source tables."""
import math
import os
os.environ.setdefault('POLARS_MAX_THREADS',os.environ.get('DATA_VIZ_QUERY_THREADS','2'))
import polars as pl
from fastapi import HTTPException
from . import engine as sql, storage
from .query_models import CrossFilter

SLOTS=sql.SLOTS


def collect(frame, *, engine='streaming'):
    if not SLOTS.acquire(timeout=120): raise HTTPException(503,'Polars 쿼리 대기열이 가득 찼습니다.')
    try:
        # Polars background=True calls collect_concurrently and bypasses its
        # streaming engine. Keep native streaming synchronous inside the backend
        # worker/thread, and use the persistent job API for asynchronous work.
        return frame.collect(engine=engine)
    except pl.exceptions.PolarsError as exc:
        raise HTTPException(422,'Polars 처리에 실패했습니다. 키 자료형·스키마와 서버 자원을 확인해 주세요.') from exc
    finally: SLOTS.release()


def clean(value, *, exact_decimals=False):
    if isinstance(value,float): return value if math.isfinite(value) else None
    if isinstance(value,dict): return {key:clean(item,exact_decimals=exact_decimals) for key,item in value.items()}
    if isinstance(value,(list,tuple)): return [clean(item,exact_decimals=exact_decimals) for item in value]
    if isinstance(value,bytes): return value.hex()
    if hasattr(value,'isoformat'): return value.isoformat()
    if type(value).__name__=='Decimal': return str(value) if exact_decimals else float(value)
    return value


def rows(frame, *, exact_decimals=False): return clean(collect(frame).to_dicts(),exact_decimals=exact_decimals)


def dtype_name(dtype):
    mapping={pl.Int8:'TINYINT',pl.Int16:'SMALLINT',pl.Int32:'INTEGER',pl.Int64:'BIGINT',pl.UInt8:'UTINYINT',pl.UInt16:'USMALLINT',pl.UInt32:'UINTEGER',pl.UInt64:'UBIGINT',pl.Float32:'FLOAT',pl.Float64:'DOUBLE',pl.String:'VARCHAR',pl.Boolean:'BOOLEAN',pl.Date:'DATE',pl.Null:'NULL'}
    if dtype in mapping: return mapping[dtype]
    if dtype==pl.Categorical or isinstance(dtype,pl.Enum): return 'VARCHAR'
    if isinstance(dtype,pl.Datetime): return 'TIMESTAMP'
    if isinstance(dtype,pl.Decimal): return f'DECIMAL({dtype.precision},{dtype.scale})'
    return str(dtype)


def finite(column):
    value=pl.col(column).cast(pl.Float64,strict=False)
    return pl.when(value.is_finite()).then(value).otherwise(None)


def coordinate(column, dtype):
    # Float microseconds retain sub-millisecond ordering; naive timestamps mean UTC.
    return pl.col(column).cast(pl.Datetime('us')).dt.epoch('us') / 1000.0 if sql.temporal(dtype) else finite(column)


def category(column): return pl.col(column).cast(pl.String,strict=False)


def _temporal_membership(frame, column, values):
    """Compare native SQL-minted temporal labels through bounded integer literals.

    Only caller-supplied filter tokens (<=200), never source rows, enter DuckDB.
    Canonical-string validation preserves the existing SQL VARCHAR-IN contract;
    parsing does not widen a finer token to a coarser source timestamp.
    """
    dtype=frame.collect_schema()[column]
    if dtype==pl.Date:
        cast='DATE';coordinate=pl.col(column).cast(pl.Int32)
        expression="date_diff('day',DATE '1970-01-01',valid)"
    elif isinstance(dtype,pl.Datetime):
        unit='us' if dtype.time_zone else dtype.time_unit
        cast='TIMESTAMPTZ' if dtype.time_zone else {'ns':'TIMESTAMP_NS','us':'TIMESTAMP','ms':'TIMESTAMP_MS'}[unit]
        coordinate=pl.col(column).dt.epoch(unit)
        expression={'ns':'epoch_ns(valid)','us':'epoch_us(valid)','ms':'epoch_ms(valid)'}[unit]
    else:
        return category(column).is_in(values)
    if not values:return pl.lit(False)
    with sql.session() as connection:
        connection.execute("SET TimeZone='UTC'")
        rows=connection.execute(f"""SELECT {expression} FROM (
            SELECT CASE WHEN isfinite(value) AND CAST(value AS VARCHAR)=raw THEN value END AS valid
            FROM (SELECT raw,TRY_CAST(raw AS {cast}) AS value FROM UNNEST(?::VARCHAR[]) t(raw)))""",[values]).fetchall()
    native=[row[0] for row in rows if row[0] is not None]
    return coordinate.is_in(native) if native else pl.lit(False)


def _canonical_float_selection_labels(dtype, values):
    """Mint SQL-native tokens from <=200 bounded rendered category labels only.

    This is a selection producer, not a reinterpretation of incoming filters.
    The caller retains existing presentation labels and nonfinite legacy tokens.
    """
    dtype=dtype.upper()
    if dtype not in {'FLOAT','REAL','FLOAT32','DOUBLE','FLOAT64'} or not values:return values
    if len(values)>200:raise HTTPException(422,'Native category selection output exceeds its bounded label budget.')
    cast='FLOAT' if dtype in {'FLOAT','REAL','FLOAT32'} else 'DOUBLE'
    with sql.session() as connection:
        return [row[0] for row in connection.execute(f"""SELECT CASE WHEN isfinite(value)
            THEN CAST(value AS VARCHAR) ELSE raw END
            FROM (SELECT raw,TRY_CAST(raw AS {cast}) AS value FROM UNNEST(?::VARCHAR[]) t(raw))""",[values]).fetchall()]


def _float_membership(frame, column, values):
    """Keep legacy labels and add exact SQL-canonical Float32/64 tokens."""
    legacy=category(column).is_in(values)
    dtype=frame.collect_schema()[column]
    if dtype not in (pl.Float32,pl.Float64) or not values:return legacy
    cast='FLOAT' if dtype==pl.Float32 else 'DOUBLE'
    # Only finite canonical literals are added: e.g. '01' is never rewritten to1.
    with sql.session() as connection:
        native=[row[0] for row in connection.execute(f"""SELECT CASE
            WHEN isfinite(value) AND CAST(value AS VARCHAR)=raw THEN value END
            FROM (SELECT raw,TRY_CAST(raw AS {cast}) AS value FROM UNNEST(?::VARCHAR[]) t(raw))""",[values]).fetchall() if row[0] is not None and row[0]!=0]
    # Signed zero retains string identity; grouped zero edges explicitly mint both aliases.
    return legacy | pl.col(column).is_in(native) if native else legacy


def apply_filters(frame,conditions,columns):
    for condition in conditions:
        if condition.column not in columns: raise HTTPException(422,f'필터 열이 없습니다: {condition.column}')
        if condition.operator=='in':
            values=[v for v in condition.values if v is not None]
            dtype=columns[condition.column]
            predicate=(_temporal_membership(frame,condition.column,values) if sql.temporal(dtype)
                       else _float_membership(frame,condition.column,values) if sql.numeric(dtype)
                       else category(condition.column).is_in(values))
            if None in condition.values: predicate=predicate.fill_null(False) | pl.col(condition.column).is_null()
        else:
            dtype=columns[condition.column]
            if not (sql.numeric(dtype) or sql.temporal(dtype)): raise HTTPException(422,'수치형 또는 날짜·시간 열의 범위가 필요합니다.')
            value=coordinate(condition.column,dtype);predicate=value.is_not_null()
            if condition.lower is not None: predicate=predicate & (value>=condition.lower)
            if condition.upper is not None: predicate=predicate & (value<=condition.upper if condition.upper_inclusive else value<condition.upper)
        frame=frame.filter(predicate)
    return frame


def source(identifier,seen=None):
    value=_source(identifier,seen)
    if seen is not None:return value
    from .features.relationships.execution import polars
    return polars(identifier,value)


def _source(identifier,seen=None):
    seen=set() if seen is None else set(seen)
    if identifier in seen or len(seen)>=12: raise HTTPException(422,'순환 또는 과도하게 깊은 데이터 정의입니다.')
    seen.add(identifier);definition=storage.definition(identifier)
    if definition['kind']=='file':
        if 'object' in definition:
            from .cluster.ranged import parquet
            return parquet(definition['object'])
        if 'external_files' in definition:
            from .imports import checked_paths
            return pl.scan_parquet(checked_paths(definition),hive_partitioning=definition.get('hive_partitioning',False))
        path=(storage.catalog_path().parent/definition['path']).resolve()
        if not path.is_relative_to(storage.catalog_path().parent.resolve()) or not path.is_file(): raise HTTPException(404,'Parquet 파일이 없습니다.')
        return pl.scan_parquet(path)
    if definition['kind']=='join':
        left,right=source(definition['left_id'],seen),source(definition['right_id'],seen)
        left_keys=[key['left'] for key in definition['keys']];right_keys=[key['right'] for key in definition['keys']]
        left_schema,right_schema=left.collect_schema(),right.collect_schema()
        left_info=storage.metadata_profile(definition['left_id']);right_info=storage.metadata_profile(definition['right_id'])
        left_null={col['name'] for col in left_info['columns'] if col['missing']==left_info['rows']}
        right_null={col['name'] for col in right_info['columns'] if col['missing']==right_info['rows']}
        for a,b in zip(left_keys,right_keys):
            if left_schema[a]==right_schema[b]: continue
            target=None
            if a in left_null: target=right_schema[b]
            elif b in right_null: target=left_schema[a]
            elif left_schema[a].is_numeric() and right_schema[b].is_numeric():
                target=pl.Float64 if left_schema[a].is_float() or right_schema[b].is_float() or isinstance(left_schema[a],pl.Decimal) or isinstance(right_schema[b],pl.Decimal) else pl.Int64
            elif dtype_name(left_schema[a])==dtype_name(right_schema[b])=='VARCHAR': target=pl.String
            if target is not None:
                left=left.with_columns(pl.col(a).cast(target));right=right.with_columns(pl.col(b).cast(target))
        right=right.rename(definition['right_columns'])
        right_keys=[definition['right_columns'][key] for key in right_keys]
        return left.join(right,left_on=left_keys,right_on=right_keys,how=definition['how'],coalesce=False,nulls_equal=False).select(definition['left_columns']+list(definition['right_columns'].values()))
    if definition['kind']=='pivot':
        parent=source(definition['source_id'],seen)
        parent=apply_filters(parent,[CrossFilter(**value) for value in definition['filters']],definition['source_columns'])
        measure=finite(definition['value']) if sql.numeric(definition['source_columns'][definition['value']]) else pl.col(definition['value'])
        expressions=[]
        for key in definition['values']:
            value=pl.when(pl.col(definition['column']).cast(pl.String)==key).then(measure).otherwise(None)
            aggregate={'sum':value.sum,'mean':value.mean,'count':value.count,'median':value.median,'min':value.min,'max':value.max}[definition['aggregation']]()
            if definition['aggregation']!='count': aggregate=pl.when(value.count()>0).then(aggregate).otherwise(None)
            expressions.append(aggregate.alias(key))
        return parent.group_by(definition['rows']).agg(expressions)
    raise HTTPException(422,'지원하지 않는 데이터 정의입니다.')


def profile(identifier):
    from .features.datasets.profile_numeric import needs_recovery, recover_chunk, summary_column
    frame=source(identifier,seen=set());schema=frame.collect_schema()
    if not schema or any(dtype.is_nested() for dtype in schema.values()): raise HTTPException(422,'중첩 없는 표를 준비해 주세요.')
    definition=storage.definition(identifier)
    if definition['kind']=='file' and 'object' in definition:
        from .cluster.ranged import row_count
        count=row_count(definition['object'])
    else:count=int(collect(frame.select(pl.len())).item())
    approximate=count>100000
    bounded_numeric_batches=(definition['kind']=='file' and len(schema)>=sql.WIDE_PROFILE_COLUMNS
                             and count*sql.PROFILE_BATCH_COLUMNS<=sql.FIXED_PROFILE_BATCH_CELLS)
    columns=[];summary=[];items=list(schema.items())
    for start in range(0,len(items),sql.PROFILE_BATCH_COLUMNS):
        chunk=items[start:start+sql.PROFILE_BATCH_COLUMNS];terms=[]
        for index,(name,dtype) in enumerate(chunk):
            value=pl.col(name)
            terms.extend([value.null_count().alias(f'm{index}'),(value.drop_nulls().approx_n_unique() if approximate else value.drop_nulls().n_unique()).alias(f'u{index}')])
            if dtype.is_numeric():
                value=finite(name)
                # A list-literal is_in inside this mixed aggregate causes Polars
                # 1.44's streaming planner to materialize the finite column. Two
                # scalar comparisons keep identical null/0/1 semantics and stream.
                terms.extend([value.count().alias(f'n{index}'),value.mean().alias(f'a{index}'),value.min().alias(f'l{index}'),value.max().alias(f'h{index}'),value.std(ddof=1).alias(f's{index}'),((value!=0)&(value!=1)).sum().alias(f'b{index}'),(value.drop_nulls().approx_n_unique() if approximate else value.drop_nulls().n_unique()).alias(f'f{index}')])
                if not approximate:terms.append(value.median().alias(f'd{index}'))
        aggregates=frame.select(terms)
        if bounded_numeric_batches and all(dtype.is_numeric() for _,dtype in chunk):
            # For a small fixed-width projection, skip streaming setup. The
            # Parquet scan still projects only this chunk's columns.
            stats=clean(collect(aggregates,engine='in-memory').row(0,named=True))
        else:
            stats=rows(aggregates)[0]
        if approximate:
            # Use a bounded t-digest for large-population medians; avoid materializing
            # every value in a Polars exact median aggregate. Only at registration.
            medians=[f'approx_quantile({sql.finite(name)},0.5) AS d{index}' for index,(name,dtype) in enumerate(chunk) if dtype.is_numeric()]
            if medians:
                with sql.session() as connection:
                    stats.update(sql.rows(connection,f'SELECT {",".join(medians)} FROM ({sql.source(identifier)})')[0])
        native_chunk=[(name,dtype_name(dtype)) for name,dtype in chunk]
        if needs_recovery(stats,native_chunk):
            with sql.session() as connection:
                stats=recover_chunk(connection,sql.source(identifier),native_chunk,approximate)
        for index,(name,dtype) in enumerate(chunk):
            columns.append({'name':name,'dtype':dtype_name(dtype),'numeric':dtype.is_numeric(),'missing':stats[f'm{index}'],'unique':stats[f'u{index}'],'unique_approximate':approximate})
            if dtype.is_numeric(): summary.append(summary_column(stats,index,name,approximate))
    selected,limit,preview_meta=sql.preview_window(schema)
    return {'rows':count,'columns':columns,'summary':summary,'preview':rows(frame.select(selected).limit(limit),exact_decimals=True),**preview_meta,'engine':'polars','profile_cached':True,'statistics_version':1}


def unsafe_reason(identifier,seen=None,*,definition=None):
    """Use the spilling engine for large join build sides or huge pivot states."""
    seen=set() if seen is None else set(seen)
    if identifier in seen: return '복잡한 관계 정의'
    seen.add(identifier)
    if definition is None:
        definition=storage.definition(identifier)
    if definition['kind']=='join':
        right=storage.metadata_profile(definition['right_id']);left=storage.metadata_profile(definition['left_id'])
        if min(left['rows'],right['rows'])>1_000_000 or (definition['how']=='left' and right['rows']>1_000_000): return '큰 join build-side의 디스크 spill'
        return unsafe_reason(definition['left_id'],seen) or unsafe_reason(definition['right_id'],seen)
    if definition['kind']=='pivot':
        parent=storage.metadata_profile(definition['source_id']);cardinality=1
        for column in parent['columns']:
            if column['name'] in definition['rows']: cardinality*=max(1,column['unique'])
        if cardinality>200000: return '큰 pivot group-state의 디스크 spill'
        if definition['aggregation']=='median' and parent['rows']>100000: return '정확한 대용량 중앙값의 spill 가능한 실행'
        return unsafe_reason(definition['source_id'],seen)
    return None
