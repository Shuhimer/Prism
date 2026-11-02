"""Explicit execution policy, with transparent spill-engine fallback."""
import os
from . import engine, storage


def backend():
    value=os.environ.get('DATA_VIZ_EXECUTION_ENGINE','polars')
    if value not in {'polars','duckdb'}: raise ValueError('DATA_VIZ_EXECUTION_ENGINE must be polars or duckdb')
    return value


def profile(identifier):
    if backend()=='polars':
        from . import polars_engine as p
        reason=p.unsafe_reason(identifier)
        if not reason: return p.profile(identifier)
    return storage.profile_source(engine.source(identifier))


def chart(identifier,config):
    reason=None
    if backend()=='polars':
        from . import polars_charts,polars_engine as p
        reason=p.unsafe_reason(identifier)
        profile=storage.get(identifier)
        if config.kind=='box' and profile['rows']>100000: reason='대용량 상자그림의 bounded 근사 분위수'
        if config.aggregation=='median' and profile['rows']>100000: reason='정확 중앙값의 spill 실행'
        grouping=[config.x]+([config.group] if config.kind=='stacked' else [])
        cardinality=1
        for col in profile['columns']:
            if col['name'] in grouping: cardinality*=max(1,col['unique'])
        if cardinality>200000 and config.kind not in {'scatter','bubble','histogram','heatmap'}: reason='고카디널리티 집계의 디스크 spill'
        if not reason: return polars_charts.prepare(identifier,config)
    from . import sql_charts
    result=sql_charts.prepare(identifier,config)
    if reason: result['fallback_reason']=reason;result['note']+=' · DuckDB 보조 경로: '+reason
    return result


def query(identifier,spec):
    if backend()=='polars':
        from . import polars_engine as p
        from .relational import describe
        if not p.unsafe_reason(identifier):
            from fastapi import HTTPException
            columns=describe(identifier);selected=spec.columns or list(columns)
            if len(set(selected))!=len(selected) or any(col not in columns for col in selected): raise HTTPException(422,'조회할 열을 확인해 주세요.')
            frame=p.apply_filters(p.source(identifier),spec.filters,columns).select(selected).slice(spec.offset,spec.limit+1)
            data=p.rows(frame)
            return {'columns':selected,'rows':data[:spec.limit],'returned_rows':min(len(data),spec.limit),'has_more':len(data)>spec.limit,'limit':spec.limit,'offset':spec.offset,'engine':'polars'}
    from .relational import table_query
    return {**table_query(identifier,spec),'engine':'duckdb'}
