"""Share the projected read for compatible scatter previews of one snapshot."""

from collections import defaultdict
from dataclasses import dataclass

from fastapi import HTTPException

from ... import engine, execution, polars_engine as p, storage
from ...charts import ChartRequest, axis_type, finish_axes
from ...cluster.context import identity
from ..datasets import point_samples
from ..relationships.execution import scope
from .contracts import extended, validate
from .point_budget import budget, note
from .point_sampling import complete_coordinates, indices


MAX_CONFIGS = 4
MAX_PROJECTED_ROWS = 20_000


@dataclass
class Preview:
    index: int
    config: ChartRequest
    cap: int
    sampled_rows: list[int] | None


def _candidate(config):
    return (not config.include_selections and config.kind == 'scatter'
            and config.point_mode == 'sample' and not config.metric
            and config.relationship_revision is None
            and not (config.cross_filters or config.related_filters or config.filter_column
                     or config.filter_value or config.group or config.size))


def _read(identifier, previews, population):
    x = previews[0].config.x
    names = list(dict.fromkeys([x, *(item.config.y for item in previews)]))
    positions = {name: index for index, name in enumerate(names)}
    with scope(identifier, [], None):
        projected = [f'point_{i}' for i in range(len(names))]
        frame = p.source(identifier).select(p.pl.col(name).alias(alias) for name, alias in zip(names, projected))
        frame = frame.with_row_index('ordinal')
        full_projection = any(item.sampled_rows is None for item in previews)
        if full_projection:
            frame = frame.limit(population + 1)
        else:
            ordinals = sorted({row for item in previews for row in item.sampled_rows})
            values = p.pl.Series('ordinals', ordinals, dtype=p.pl.get_index_type())
            frame = frame.filter(p.pl.col('ordinal').is_in(values.implode()))
        frame = frame.with_columns(p.finite(alias).alias(alias) for alias in projected)
        rows = {row[0]: row[1:] for row in p.collect(frame).iter_rows()}
    if full_projection and len(rows) != population:
        return {}
    return {item.index: _points(item, rows, positions[x], positions[item.config.y]) for item in previews}


def _points(item, rows, x, y):
    if item.sampled_rows is None:
        ordered_rows = (rows[ordinal] for ordinal in range(len(rows)))
        coordinates = [(row[x], row[y]) for row in ordered_rows if row[x] is not None and row[y] is not None]
        # The independent sparse-overflow branch uses a Polars bottom-k priority sample.
        if len(coordinates) > item.cap:
            return None
    else:
        if any(index not in rows for index in item.sampled_rows):
            return None
        coordinates = [(rows[index][x], rows[index][y]) for index in item.sampled_rows]
        if any(a is None or b is None for a, b in coordinates):
            return None
    return [{'x': a, 'y': b, 'size': 1, 'group': '전체'} for a, b in coordinates] or None


@storage.pinned_entry
@storage.chart_entry
def prepare(identifier: str, configs: list[ChartRequest]) -> list[dict | None]:
    """Return compact Polars results in request order, with None for individual execution."""
    results = [None] * len(configs)
    if not 2 <= len(configs) <= MAX_CONFIGS or execution.backend() != 'polars':
        return results
    candidates = [(index, config) for index, config in enumerate(configs) if _candidate(config)]
    if len(candidates) < 2:
        return results

    profile = storage.chart_profile(identifier)
    definition = storage.definition(identifier)
    population = profile['rows']
    if definition.get('kind') != 'file' or 'external_files' in definition or not 0 < population < 2**32:
        return results

    columns = {col['name']: col['dtype'] for col in profile['columns']}
    nonnull = {col['name'] for col in profile['columns'] if col.get('missing') == 0}
    groups = defaultdict(list)
    for index, config in candidates:
        if config.aggregation == 'median' and population > 100_000:
            continue  # The independent engine routes this configuration to DuckDB.
        if not all(engine.numeric(columns.get(name, '')) for name in (config.x, config.y)) or extended(config, columns):
            continue
        try:
            validate(config, columns)
        except HTTPException:
            continue
        cap = budget(config)
        if population > cap and complete_coordinates(profile, [config.x, config.y]):
            if {config.x, config.y} <= nonnull and config.max_points <= cap <= MAX_PROJECTED_ROWS:
                groups[config.x].append(Preview(index, config, cap, indices(population, cap)))
        elif population <= MAX_PROJECTED_ROWS:
            groups[config.x].append(Preview(index, config, cap, None))

    compatible = [previews for previews in groups.values() if len(previews) >= 2]
    if not compatible:
        return results
    total, maximum = point_samples.limits()
    cache_source = None
    if maximum:
        cache_source = {
            'workspace': identity().workspace, 'catalog': storage.catalog_path(),
            'physical': storage.resolve_identifier(identifier), 'definition': definition,
        }
    for previews in compatible:
        cache_paths = {}
        if cache_source is not None:
            for item in previews:
                folder, digest = point_samples.snapshot_location(item.config, 'polars', cap=item.cap, **cache_source)
                path = folder / (digest + '.json')
                cache_paths[item.index] = path
                cached = point_samples.read(path, maximum)
                if cached is not None:
                    cached.pop('selections', None)
                    results[item.index] = cached
        pending = [item for item in previews if results[item.index] is None]
        if len(pending) < 2 or sum(len(item.sampled_rows or []) for item in pending) > MAX_PROJECTED_ROWS:
            continue
        try:
            found = _read(identifier, pending, population)
        except HTTPException:
            continue
        for item in pending:
            data = found.get(item.index)
            if data is None:
                continue
            result = {
                'kind': 'scatter', 'total_rows': population, 'source_rows': population,
                'truncated': item.sampled_rows is not None, 'engine': 'polars',
                'x_axis_type': axis_type(item.config, columns), 'data': data,
                'point_mode': item.config.point_mode, 'displayed_rows': len(data),
                'note': 'Polars streaming · ' + note(item.config, len(data), item.sampled_rows is not None),
            }
            results[item.index] = finish_axes(result, item.config)
            path = cache_paths.get(item.index)
            if path is not None:
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    point_samples.publish(path.parent, path, result, total, maximum)
                except (OSError, ValueError):
                    pass  # Availability must not change the preview result.
    return results
