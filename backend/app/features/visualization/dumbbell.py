"""Bounded category comparisons using stable, complete-pair means."""
import math

from fastapi import HTTPException

from ... import engine as e
from ...charts import display_categories, selection, value_condition

MAX_CATEGORIES = 200


def run(source, result):
    config = source.config
    if config.aggregation != 'mean':
        raise HTTPException(422, 'Dumbbell comparisons support mean aggregation only.')
    group = e.category(config.x)
    first, second = e.finite(config.y), e.finite(config.secondary_y)
    base = f'SELECT {group} AS g,{first} AS a,{second} AS b FROM ({source.sql})'
    complete = 'a IS NOT NULL AND b IS NOT NULL'
    stats_sql = f'SELECT g,count(*) AS total,count(*) FILTER(WHERE {complete}) AS n,max(abs(a)) FILTER(WHERE {complete}) AS scale_a,max(abs(b)) FILTER(WHERE {complete}) AS scale_b FROM base GROUP BY g'
    stats = source.rows(f'WITH base AS ({base}) SELECT * FROM ({stats_sql}) ORDER BY g NULLS FIRST LIMIT {MAX_CATEGORIES+1}')
    if len(stats) > MAX_CATEGORIES:
        raise HTTPException(422, 'Dumbbell comparisons support at most 200 categories, including missing and excluded-only categories. Filter the category column.')
    valid_rows = sum(row['n'] for row in stats)
    excluded_rows = sum(row['total']-row['n'] for row in stats)
    if not valid_rows:
        raise HTTPException(422, 'Dumbbell comparisons require at least one finite complete measurement pair.')
    # AVG of original finite doubles can overflow its sum accumulator. Independent
    # per-endpoint scales bound normalized values to [-1,1], retaining tiny B when
    # A is huge. This remains a native grouped plan and can spill in DuckDB.
    query = f'''WITH base AS ({base}), scales AS ({stats_sql})
        SELECT s.g,s.n,s.total,
          CASE WHEN s.scale_a=0 THEN 0.0 ELSE avg(b.a/nullif(s.scale_a,0)) FILTER(WHERE b.a IS NOT NULL AND b.b IS NOT NULL)*s.scale_a END AS mean_a,
          CASE WHEN s.scale_b=0 THEN 0.0 ELSE avg(b.b/nullif(s.scale_b,0)) FILTER(WHERE b.a IS NOT NULL AND b.b IS NOT NULL)*s.scale_b END AS mean_b
        FROM scales s JOIN base b ON b.g IS NOT DISTINCT FROM s.g
        GROUP BY s.g,s.n,s.total,s.scale_a,s.scale_b
        ORDER BY s.g {'DESC' if config.sort_desc else 'ASC'} NULLS FIRST LIMIT {MAX_CATEGORIES+1}'''
    means = source.rows(query)
    projection_warning = None
    for column, scale_name in ((config.y, 'scale_a'), (config.secondary_y, 'scale_b')):
        dtype = source.columns[column].upper()
        scales = [row[scale_name] for row in stats if row['n']]
        if dtype.startswith(('DECIMAL', 'NUMERIC', 'HUGEINT', 'UHUGEINT')) or 'INT' in dtype and max(scales) >= 2**53:
            projection_warning = 'Measurements use finite float64 projections; Decimal or large integer values may lose original precision.'
    data, choices, excluded_categories = [], [], []
    for row in means:
        if not row['n']:
            excluded_categories.append({'label': row['g'], 'category': row['g'], 'source_rows': row['total'], 'excluded_rows': row['total']})
            continue
        a, b = row['mean_a'], row['mean_b']
        if a is None or b is None or not math.isfinite(a) or not math.isfinite(b):
            raise HTTPException(422, 'Unable to compute finite category means; rescale the measured columns.')
        difference = b-a
        overflow = not math.isfinite(difference)
        data.append({'label': row['g'], 'x': row['g'], 'value': a, 'secondary': b,
                     'delta': None if overflow else difference, 'count': row['n'],
                     'excluded_rows': row['total']-row['n'], 'delta_status': 'overflow' if overflow else 'finite'})
        choices.append(selection(f'{config.x}: {row["g"]} · selects all {row["total"]} category rows', value_condition(config.x, row['g'])))
    # Include excluded-only NULL categories in the same display namespace. Raw x,
    # metadata category, and already constructed predicates retain their identity.
    display_categories({'data': data + excluded_categories})
    result.update(data=data, selections=choices, x_axis_type='category', x_label=config.x,
                  y_label=config.y, secondary_label=config.secondary_y,
                  comparison={'aggregation': 'mean', 'pair_policy': 'complete', 'coordinate_type': 'float64',
                              'valid_rows': valid_rows, 'excluded_rows': excluded_rows,
                              'category_count': len(stats), 'category_limit': MAX_CATEGORIES,
                              'excluded_categories': excluded_categories, 'projection_warning': projection_warning,
                              'selection_scope': 'all_category_rows', 'delta_definition': 'mean(second) - mean(first)',
                              'mean_algorithm': 'independently scaled per-endpoint mean'})
    result['note'] = result.get('note', '') + ' · Full filtered population; category means use the same finite complete pairs for both endpoints · Click selects all category rows, including excluded measurements · Delta = mean(second) - mean(first); overflow is reported separately'
    if excluded_categories:
        result['note'] += f' · {len(excluded_categories)} categories have no finite complete pairs and are listed in comparison.excluded_categories'
    if projection_warning:
        result['note'] += ' · ' + projection_warning
    return result
