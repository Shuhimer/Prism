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
    return storage.profile_source(engine.source(identifier,seen=set()),definition=storage.definition(identifier))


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
    definition = None
    if backend()=='polars' and not spill_reason():
        from . import polars_engine as p
        definition = storage.definition(identifier)
        if not p.unsafe_reason(identifier, definition=definition):
            from .features.tables import operations as table_operations, paging
            profile=storage.metadata_profile(identifier) if spec.related_filters else storage.get(identifier, dimensions_only=True)
            columns={column['name']:column['dtype'] for column in profile['columns']}
            selected,limit,window=engine.query_window(columns,spec)
            kind=definition['kind']
            sort_names,descending,ordinal=(),(),None
            if spec.sort or kind!='file':
                sort_names,descending,ordinal=table_operations.ordering(spec,columns,physical_profile=profile if kind=='file' else None)
                if selected and table_operations.sorted_page_requires_spill(profile['rows'],len(set(sort_names).union(selected))):
                    from .relational import table_query
                    return {**table_query(identifier,spec,profile=profile,definition=definition),'engine':'duckdb'}
            row_order='snapshot' if kind=='file' else 'lexicographic_all_columns'
            if ordinal is None:
                source=p.source(identifier)
            else:
                from .features.relationships.execution import polars as apply_relationships
                source=apply_relationships(identifier,p.source(identifier,seen=set()).with_row_index(ordinal))
            frame=table_operations.polars_filter(source,spec,columns)
            ordered=frame
            if sort_names:
                ordered=frame.sort(sort_names,descending=descending,nulls_last=True,maintain_order=True)
                if spec.sort: row_order='user_sorted'
            filtered=bool(spec.filters or spec.related_filters or spec.table_filters)
            key=paging.count_key(identifier,spec,definition,'polars') if filtered else None
            data=p.rows(ordered.select(selected).slice(spec.offset,limit+1),exact_decimals=True) if selected else []
            total_rows=profile['rows']
            if filtered:
                total_rows = paging.filtered_total(
                    key, offset=spec.offset, limit=limit, page_size=len(data) if selected else None,
                    count=lambda: int(p.collect(frame.select(p.pl.len())).item()),
                )
            return {'columns':selected,'column_types':{c:columns[c] for c in selected},'rows':data[:limit],'returned_rows':min(len(data),limit),'has_more':len(data)>limit,'limit':limit,'offset':spec.offset,**window,'total_rows':total_rows,'row_order':row_order,'engine':'polars'}
    from .relational import table_query
    return {**table_query(identifier,spec,definition=definition),'engine':'duckdb'}


@storage.pinned_entry
@measured
@storage.chart_entry
def chart(identifier,config):
    from .features.relationships.execution import scope
    from .features.metrics.service import bound
    with bound(identifier,config) as (effective,metric):
        with scope(identifier,effective.related_filters,effective.relationship_revision) as relation_inputs:
            if metric and metric.get('calculation','aggregate')!='aggregate':
                from . import sql_charts
                result=sql_charts.prepare(identifier,effective)
                result['note'] += ' · Typed KPI aggregate (DuckDB spill)'
                if metric['calculation'] == 'ratio':
                    result['note'] += '; zero denominator is missing'
            else:result=_chart(identifier,effective)
        result = finish_chart(identifier,effective,result,metric)
        if getattr(config, 'prompt_evidence', False) and config.include_selections:
            from .features.agent_support.prompt_chart_receipts import issue
            receipt = issue(identifier, config, effective, result, relation_inputs)
            if receipt is not None:
                result['prompt_evidence'] = receipt
        return result


def finish_chart(identifier, config, result, metric=None, *, snapshot=None):
    from .result_basis import capture, input_snapshot

    snapshot = snapshot or input_snapshot(identifier)

    result = result.copy()
    if not config.include_selections:
        result.pop('selections', None)
    result['provenance'] = {'dataset_id': identifier, 'version_id': snapshot[0]}
    if metric:
        result['metric'] = {key: metric[key] for key in ('id','version','name','description','unit','measure','aggregation','data_policy','physical_version_id','grain_columns','grain_verified','scope_note')}
        result['metric'].update({key: metric.get(key) for key in ('created_at','calculation','denominator','denominator_aggregation')})
    result['basis'] = capture(identifier, 'current_query', config.model_dump(exclude={'preview_only', 'prompt_evidence', 'presentation'}), result, snapshot=snapshot)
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
