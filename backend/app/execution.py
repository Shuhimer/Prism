from .measurements import measured
"""Explicit execution policy, with transparent spill-engine fallback."""
import os
from . import engine, storage
from .features.relationships.execution import spill_reason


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


def _chart(identifier,config):
    from .features.visualization.contracts import validate, extended
    profile=storage.chart_profile(identifier)
    columns={c['name']:c['dtype'] for c in profile['columns']}
    validate(config,columns)
    if extended(config,columns):
        from .features.visualization.service import prepare
        return prepare(identifier,config)
    reason=None
    if backend()=='polars':
        from . import polars_charts,polars_engine as p
        reason=spill_reason() or p.unsafe_reason(identifier)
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


@storage.pinned_entry
def _query(identifier,spec):
    if backend()=='polars':
        from . import polars_engine as p
        from .relational import describe
        if not (spill_reason() or p.unsafe_reason(identifier)):
            columns=describe(identifier)
            selected,limit,window=engine.query_window(columns,spec)
            kind=storage.definition(identifier)['kind']
            row_order='snapshot' if kind=='file' else 'lexicographic_all_columns'
            from .features.tables import operations as table_operations
            frame=table_operations.polars_filter(p.source(identifier),spec,columns)
            total_rows=storage.metadata_profile(identifier)['rows'] if not (spec.filters or spec.related_filters or spec.table_filters) else int(p.collect(frame.select(p.pl.len())).item())
            if spec.sort or kind!='file':
                names,descending=table_operations.ordering(spec,columns)
                frame=frame.sort(names,descending=descending,nulls_last=True,maintain_order=True)
                if spec.sort: row_order='user_sorted'
            data=p.rows(frame.select(selected).slice(spec.offset,limit+1),exact_decimals=True) if selected else []
            return {'columns':selected,'column_types':{c:columns[c] for c in selected},'rows':data[:limit],'returned_rows':min(len(data),limit),'has_more':len(data)>limit,'limit':limit,'offset':spec.offset,**window,'total_rows':total_rows,'row_order':row_order,'engine':'polars'}
    from .relational import table_query
    return {**table_query(identifier,spec),'engine':'duckdb'}


@storage.pinned_entry
@measured
@storage.chart_entry
def chart(identifier,config):
    from .features.relationships.execution import scope
    from .features.metrics.service import bound
    with bound(identifier,config) as (effective,metric):
        with scope(identifier,effective.related_filters,effective.relationship_revision):
            if metric and metric.get('calculation','aggregate')!='aggregate':
                from . import sql_charts
                result=sql_charts.prepare(identifier,effective)
                result['note']+=' · Typed KPI aggregate (DuckDB spill); zero denominator is missing'
            else:result=_chart(identifier,effective)
        result['provenance']={'dataset_id':identifier,'version_id':storage.resolve_identifier(identifier)}
        if metric:
            result['metric']={key:metric[key] for key in ('id','version','name','description','unit','measure','aggregation','data_policy','physical_version_id','grain_columns','grain_verified','scope_note')}
            result['metric'].update({key:metric.get(key) for key in ('created_at','calculation','denominator','denominator_aggregation')})
        from .result_basis import capture
        result['basis'] = capture(identifier,'current_query',effective.model_dump(),result)
    return result


@storage.pinned_entry
@measured
@storage.metadata_entry
def query(identifier,spec):
    from .result_basis import capture
    from .features.relationships.execution import scope
    with scope(identifier,spec.related_filters,spec.relationship_revision):
        result = _query(identifier,spec)
    result['basis'] = capture(identifier,'current_query',spec.model_dump(),result)
    return result
