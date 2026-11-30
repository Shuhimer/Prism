"""Rendering budgets never silently turn a full-population request into a sample."""
import os
from fastapi import HTTPException


def budget(config, legacy_cap=None):
    maximum = max(1, int(os.environ.get('PRISM_CHART_MAX_FULL_POINTS', '200000')))
    if config.kind not in {'scatter','bubble'}:
        return min(config.max_points, legacy_cap or 5000)
    return maximum if config.point_mode=='full' else min(config.max_points,maximum)


def overflow(config, cap):
    if config.point_mode=='full' or config.kind in {'scatter','bubble'} and config.max_points>cap:
        raise HTTPException(422, f'This request exceeds the server rendering limit of {cap:,} points. Use a smaller sample, filters, or the 2D density chart to aggregate the full population. Administrators can configure PRISM_CHART_MAX_FULL_POINTS.')


def note(config, count, sampled):
    return f'{count:,} valid points displayed · '+('deterministic sample of filtered rows' if sampled else 'all valid filtered rows; no sampling')


def sql_points(connection, query, config, source_rows, cap):
    """Probe one valid row beyond the cap before materializing Python records."""
    from ... import engine
    if source_rows <= cap:
        rows = engine.rows(connection, f'SELECT * FROM ({query}) LIMIT {cap + 1}')
        if len(rows) <= cap:
            return rows, False
        del rows  # A changed source may have outgrown its recorded count.
    elif connection.execute(f'SELECT 1 FROM ({query}) LIMIT 1 OFFSET {cap}').fetchone() is None:
        # The source is large but enough coordinates were null or nonfinite.
        return engine.rows(connection, f'SELECT * FROM ({query}) LIMIT {cap}'), False
    overflow(config, cap)
    return engine.rows(connection, f'SELECT * FROM ({query}) USING SAMPLE reservoir({cap} ROWS) REPEATABLE(42)'), True
