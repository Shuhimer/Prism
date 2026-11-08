"""Full-population ECDFs over the shared finite DOUBLE chart coordinate.

Only bounded sufficient aggregates leave DuckDB. Large distinct populations use
common bins, preserving every valid observation and explicit strict prefixes.
"""
import json
import math

from fastapi import HTTPException

from ... import engine as e
from ...charts import range_condition, selection, value_condition

EXACT_POINTS = 5000
MAX_GROUPS = 12


def _edges(low, high, bins):
    # Convex interpolation avoids overflowing high-low for opposite extremes.
    values = [low]
    for index in range(1, bins):
        fraction = index / bins
        edge = low * (1 - fraction) + high * fraction
        if not math.isfinite(edge):
            raise HTTPException(422, 'Cannot construct finite cumulative-distribution boundaries.')
        values.append(min(high, max(low, edge)))
    values.append(high)
    return sorted(set(values))


def run(source, result):
    config = source.config
    value = e.finite(config.y)
    group = e.category(config.group) if config.group else "'All'"
    base = f'SELECT {group} AS g,{value} AS v FROM ({source.sql})'
    stats = source.rows(f'SELECT g,count(*) AS n,count(v) AS valid_rows,min(v) AS lo,max(v) AS hi FROM ({base}) GROUP BY g ORDER BY g NULLS FIRST LIMIT {MAX_GROUPS+1}')
    if len(stats) > MAX_GROUPS:
        raise HTTPException(422, 'Cumulative distributions support at most 12 groups, including missing groups. Filter the group column.')
    valid_rows = sum(row['valid_rows'] for row in stats)
    excluded_rows = sum(row['n'] - row['valid_rows'] for row in stats)
    if not valid_rows:
        raise HTTPException(422, 'Cumulative distributions require at least one finite measured value.')
    low = min(row['lo'] for row in stats if row['valid_rows'])
    high = max(row['hi'] for row in stats if row['valid_rows'])
    # A bounded prefix can prove that the population exceeds the exact budget.
    # It cannot prove the converse: late distinct values still require the full
    # grouped fallback. This avoids a huge exact GROUP BY on high-cardinality
    # sources without changing any full-population bin counts or denominators.
    probe = source.rows(f'SELECT DISTINCT g,v FROM (SELECT g,v FROM ({base}) WHERE v IS NOT NULL LIMIT 10000) LIMIT {EXACT_POINTS+1}')
    approximate = len(probe) > EXACT_POINTS
    pairs = [] if approximate else source.rows(f'SELECT g,v,count(*) AS n FROM ({base}) WHERE v IS NOT NULL GROUP BY g,v LIMIT {EXACT_POINTS+1}')
    approximate = approximate or len(pairs) > EXACT_POINTS
    edges = _edges(low, high, config.bins) if approximate else []
    counts = {}
    if approximate:
        actual_bins = len(edges) - 1
        # Fixed <=60 comparisons per row; never compare N against 5,000 points.
        terms = ' '.join(f'WHEN v < {e.literal(edge)} THEN {index}' for index, edge in enumerate(edges[1:-1]))
        bucket = f'CASE {terms} ELSE {actual_bins-1} END' if terms else '0'
        rows = source.rows(f'SELECT g,{bucket} AS bucket,count(*) AS n FROM ({base}) WHERE v IS NOT NULL GROUP BY g,bucket')
        for row in rows:
            counts.setdefault(row['g'], {})[row['bucket']] = row['n']
    else:
        for row in pairs:
            counts.setdefault(row['g'], {})[row['v']] = row['n']
        actual_bins = 0

    dtype = source.columns[config.y].upper()
    integer = any(part in dtype for part in ('INT', 'LONG'))
    precision_warning = None
    if dtype.startswith(('DECIMAL', 'NUMERIC', 'HUGEINT', 'UHUGEINT')) or integer and max(abs(low), abs(high)) >= 2**53:
        precision_warning = 'Coordinates and selections use finite float64 projections; distinct original Decimal or large integer values may merge into ties.'
    has_null = any(row['g'] is None for row in stats)
    display = lambda label: '(결측)' if label is None else json.dumps(label, ensure_ascii=False) if has_null else label
    group_counts = [{'label': display(row['g']), 'group': row['g'], 'source_rows': row['n'], 'valid_rows': row['valid_rows'], 'excluded_rows': row['n']-row['valid_rows']} for row in stats]
    data, selections = [], []
    for stat in stats:
        if not stat['valid_rows']:
            continue
        label = stat['g']
        group_conditions = [value_condition(config.group, label)] if config.group else []
        anchor = low if approximate else stat['lo']
        data.append({'x': anchor, 'label': str(anchor), 'value': 0.0, 'group': label, 'count': 0, 'cumulative_count': 0, 'upper_inclusive': False, 'synthetic': True})
        selections.append(selection('Synthetic zero anchor; no observations selected'))
        cumulative = 0
        entries = [(index, edges[index+1], counts.get(label, {}).get(index, 0)) for index in range(actual_bins)] if approximate else [(None, x, n) for x, n in sorted(counts[label].items())]
        for index, x, n in entries:
            cumulative += n
            inclusive = not approximate or index == actual_bins-1
            row = {'x': x, 'label': str(x), 'value': cumulative/stat['valid_rows'], 'group': label, 'count': n, 'cumulative_count': cumulative, 'upper_inclusive': inclusive, 'synthetic': False}
            if approximate:
                row.update(lower=edges[index], upper=x)
            data.append(row)
            operator = '≤' if inclusive else '<'
            selections.append(selection(f'{config.y} {operator} {x} · {display(label)} · {cumulative}/{stat["valid_rows"]}', range_condition(config.y, low, x, inclusive), *group_conditions))
    mode = 'binned' if approximate else 'exact'
    result.update(data=data, selections=selections, x_axis_type='value', x_label=config.y,
                  y_label='Cumulative probability (binned approximation)' if approximate else 'Cumulative probability', step='end',
                  distribution={'mode': mode, 'approximate': approximate, 'reason': 'More than 5000 distinct (group, projected value) points' if approximate else None,
                                'coordinate_type': 'float64', 'projection_warning': precision_warning,
                                'valid_rows': valid_rows, 'excluded_rows': excluded_rows, 'group_counts': group_counts,
                                'null_group_policy': 'included', 'edges': edges, 'bins_requested': config.bins,
                                'bins_actual': actual_bins, 'exact_point_limit': EXACT_POINTS,
                                'boundary_rule': '[lower, upper); last bin closed. Cumulative prefix < upper; last ≤ max.' if approximate else 'Right-continuous P(X ≤ x) over finite float64 coordinates.'})
    result['note'] = result.get('note', '') + (' · Full-population binned cumulative distribution approximation' if approximate else ' · Full-population exact ECDF of projected float64 coordinates') + ' · Per-group finite-value denominator; NULL/NaN/Inf excluded; missing group included · Click selects cumulative prefix; zero anchors are synthetic'
    if precision_warning:
        result['note'] += ' · ' + precision_warning
    return result
