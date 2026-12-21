"""Build authorized aggregate-only dataset metadata for agent tools."""

import time

from ... import engine, storage


def collect(identifier, request, *, deadline, validate_columns, settings):
    filtered = bool(request.filters or request.related_filters)
    if filtered:
        profile = storage.get(identifier)
    else:
        from ..datasets.statistics import ensure
        profile = ensure(identifier)
    available = {c['name']: c['dtype'] for c in profile['columns']}
    candidates = [c for c in available if request.search.casefold() in c.casefold()]
    selected = request.columns if request.columns is not None else candidates[request.offset:request.offset + request.limit]
    validate_columns(identifier, selected)
    clause = engine.where(request.filters, available) if request.filters else 'TRUE'
    result = {'dataset_id': identifier, 'physical_version_id': storage.resolve_identifier(identifier), 'total_columns': len(available), 'matched_columns': len(candidates),
              'offset': request.offset, 'has_more': request.columns is None and request.offset + len(selected) < len(candidates),
              'source_rows': profile['rows'], 'filters': [f.model_dump() for f in request.filters],
              'related_filter_count': sum(len(f.filters) for f in request.related_filters), 'columns': [],
              'approximation': {'median': 'bounded t-digest of finite values for populations over 100000 rows',
                                'distinct': 'approx_count_distinct for populations over 100000 rows'},
              'scope': 'Filtered population; sample values and raw rows are never returned.'}
    if not filtered:
        cached = {column['name']: column for column in profile['columns']}
        summaries = {item['column']: item for item in profile['summary']}
        result.update(rows=profile['rows'], statistics_source='persisted_dataset_version', statistics_version=profile['statistics_version'])
        for name in selected:
            item = {key: cached[name][key] for key in ('name', 'dtype', 'numeric', 'missing', 'unique')}
            item['unique_approximate'] = cached[name].get('unique_approximate', False)
            if item['numeric']:
                item.update({key: summaries[name].get(key) for key in ('count','mean','min','max','std','median','median_approximate','std_ddof')})
                item.update({key: summaries[name][key] for key in ('mean_status','mean_text','std_status','std_text',
                    'median_status','median_text','statistics_recovery') if key in summaries[name]})
                item['statistics_scope'] = 'unfiltered population'
            result['columns'].append(item)
        return result
    from ..relationships.execution import scope
    with scope(identifier, request.related_filters, request.relationship_revision), engine.session(
        timeout_seconds=max(.001, deadline - time.monotonic()) if deadline is not None else settings()['timeout_seconds']) as connection:
        source = engine.source(identifier)
        count = int(connection.execute(f'SELECT count(*) FROM ({source}) WHERE {clause}').fetchone()[0])
        result['rows'] = count
        cached_cols = {c['name']: c for c in profile['columns']}
        cached_summary = {s['column']: s for s in profile['summary']}
        terms = []
        for i, name in enumerate(selected):
            col = engine.ident(name)
            distinct = f'approx_count_distinct({col})' if count > 100000 else f'count(DISTINCT {col})'
            terms.extend([f'count(*)-count({col}) AS m{i}', f'{distinct} AS u{i}'])
            if engine.numeric(available[name]):
                val = engine.finite(name)
                median = f'approx_quantile({val},0.5)' if count > 100000 else f'median({val})'
                terms.extend([f'stddev_samp({val}) AS s{i}', f'{median} AS d{i}'])
                terms.extend([f'count({val}) AS n{i}', f'avg({val}) AS a{i}', f'min({val}) AS l{i}', f'max({val}) AS h{i}'])
        from duckdb import OutOfRangeException
        from ..datasets.profile_numeric import needs_recovery, recover_chunk
        filtered_sql=f'SELECT * FROM ({source}) AS metadata_input WHERE {clause}'
        items=[(name,available[name]) for name in selected]
        try:
            stats = engine.rows(connection, f'SELECT {",".join(terms)} FROM ({filtered_sql})')[0] if terms else {}
        except OutOfRangeException:
            stats=recover_chunk(connection,filtered_sql,items,count>100000)
        else:
            if needs_recovery(stats,items):stats=recover_chunk(connection,filtered_sql,items,count>100000)
        for i, name in enumerate(selected):
            cached = cached_cols[name]
            item = {k: cached[k] for k in ('name', 'dtype', 'numeric', 'missing', 'unique')}
            item['unique_approximate'] = count > 100000
            item.update(missing=stats[f'm{i}'], unique=stats[f'u{i}'])
            if engine.numeric(available[name]):
                summary = cached_summary.get(name, {})
                item.update({k: summary.get(k) for k in ('count', 'mean', 'min', 'max')})
                item.update(count=stats[f'n{i}'], mean=stats[f'a{i}'], min=stats[f'l{i}'], max=stats[f'h{i}'])
                item.update(std=stats[f's{i}'], median=stats[f'd{i}'], median_approximate=count > 100000,
                            statistics_scope='filtered population', std_ddof=1)
                if f'a{i}_status' in stats:item['statistics_recovery']='bounded_duckdb_numeric_moments'
                for prefix,label in [('a','mean'),('s','std'),('d','median')]:
                    for suffix in ('status','text'):
                        key=f'{prefix}{i}_{suffix}'
                        if key in stats:item[f'{label}_{suffix}']=stats[key]
            result['columns'].append(item)
    return result
