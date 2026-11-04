"""Selected-column descriptive summaries over a strictly bounded observation window.

Local materialized Parquet uses projection + head; synchronous virtual reads use
cached previews. Cluster workers may stage blobs and execute virtual plans: the
returned observation window is bounded, but underlying join/pivot work may not be.
"""
from collections import Counter
import json
import math

from fastapi import HTTPException
from pydantic import BaseModel, Field

from ... import assets, engine, storage
from ...cluster.context import enabled

MAX_ROWS = 1000


class DistributionRequest(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    bins: int = Field(default=12, ge=1, le=50)
    top_n: int = Field(default=10, ge=1, le=50)


def summarize(values, *, numeric, spec):
    missing = sum(value is None for value in values)
    invalid = 0
    valid = []
    for value in values:
        if value is None:
            continue
        if numeric:
            try:
                value = float(value)
            except (ValueError, TypeError, OverflowError):
                invalid += 1
                continue
            if not math.isfinite(value):
                invalid += 1
                continue
        else:
            value = str(value)
        valid.append(value)
    result = {'analyzed_rows': len(values), 'denominator': len(values),
              'missing_count': missing, 'invalid_count': invalid,
              'valid_count': len(valid), 'bins': [], 'categories': [], 'other_count': 0}
    if numeric and valid:
        low, high = min(valid), max(valid)
        if low == high:
            result['bins'] = [{'lower': low, 'upper': high, 'upper_inclusive': True, 'count': len(valid)}]
        else:
            # Weighted interpolation avoids overflow for opposite extreme floats.
            edges = [low * (1-i/spec.bins) + high * (i/spec.bins) for i in range(spec.bins+1)]
            edges[0], edges[-1] = low, high
            edges = sorted(set(edges))
            import bisect
            counts = [0] * (len(edges)-1)
            for value in valid:
                counts[min(bisect.bisect_right(edges, value)-1, len(counts)-1)] += 1
            result['bins'] = [{'lower': edges[i], 'upper': edges[i+1],
                               'upper_inclusive': i == len(counts)-1, 'count': count}
                              for i, count in enumerate(counts)]
    elif not numeric:
        ranked = sorted(Counter(valid).items(), key=lambda item: (-item[1], item[0]))
        result['categories'] = [{'value': value, 'count': count, 'percentage': count/len(values)*100}
                                for value, count in ranked[:spec.top_n]]
        result['other_count'] = sum(count for _, count in ranked[spec.top_n:])
    return result


@storage.pinned_entry
def distribution(identifier: str, spec: DistributionRequest, *, worker: bool = False):
    # Match normal dataset visibility and immutable-version authorization without
    # storage.get's legacy uncached whole-dataset profiling fallback.
    assets.visible('dataset', identifier)
    resolved = storage.resolve_identifier(identifier)
    definition = storage.definition(resolved)
    if definition['kind'] in {'join', 'pivot'} or definition.get('preparation'):
        storage.authorize_payload({'identifier': resolved})
    cluster = enabled()
    if cluster:
        from ...cluster.repository import dataset_row
        profile = dataset_row(resolved)['profile'] or {}
    else:
        with storage.connect() as connection:
            row = connection.execute('SELECT profile_json FROM datasets WHERE id=?', (resolved,)).fetchone()
        profile = json.loads(row[0]) if row and row[0] else {}
    columns = {column['name']: column for column in profile.get('columns', [])}
    local_file = not cluster and definition['kind'] == 'file' and 'path' in definition
    basis = 'cached_preview'
    values = None
    if local_file or worker:
        from ... import polars_engine as p
        frame = p.source(resolved, seen=set())
        schema = frame.collect_schema()
        if spec.column not in schema:
            raise HTTPException(422, 'Unknown distribution column')
        numeric = schema[spec.column].is_numeric()
        values = p.collect(frame.select(spec.column).head(MAX_ROWS)).get_column(spec.column).to_list()
        basis = 'first_rows'
    else:
        if columns and spec.column not in columns:
            raise HTTPException(422, 'Unknown distribution column')
        numeric = engine.numeric(columns.get(spec.column, {}).get('dtype', 'VARCHAR'))
        preview = profile.get('preview')
        selected = profile.get('preview_columns', list(preview[0]) if preview else [])
        if preview is not None and (spec.column in selected or profile.get('rows') == 0 and spec.column in columns):
            values = [row.get(spec.column) for row in preview[:MAX_ROWS]]
    total = profile.get('rows')
    result = {'dataset_id': identifier, 'version_id': resolved, 'column': spec.column,
              'kind': 'numeric' if numeric else 'categorical', 'status': 'ready' if values is not None else 'unavailable',
              'total_rows': total, 'observation_basis': basis,
              **summarize(values or [], numeric=numeric, spec=spec)}
    result['coverage'] = 'full' if values is not None and total == len(values) else 'first_rows_preview'
    if values is None:
        result['reason'] = 'No bounded cached preview is available for this column; full profiling was not run.'
    elif basis == 'cached_preview':
        result['reason'] = 'Cached preview: null values may include non-finite numbers normalized during preview serialization.'
    return result


def distribution_job(identifier: str, spec: DistributionRequest):
    from ... import accounts
    accounts.assert_active()
    return distribution(identifier, spec, worker=True)
