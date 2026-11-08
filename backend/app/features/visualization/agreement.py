"""Whole-population agreement moments with bounded derived-coordinate display."""
from decimal import Decimal, localcontext
import math

from fastapi import HTTPException

from ... import engine as e
from ...charts import range_condition, selection
from .point_sampling import indices

MAX_POINTS = 20000


def _number(value):
    """Keep raw measurement-unit text when float64 cannot encode the value."""
    raw = float(value)
    status = 'overflow' if not math.isfinite(raw) else 'underflow' if raw == 0 and value != 0 else 'finite'
    return {'value': None if status == 'overflow' else raw, 'text': format(value, '.12g'), 'status': status}


def _decimal(value):
    return Decimal.from_float(float(value))


def _display_scale(magnitude):
    return magnitude if magnitude > 1e100 or 0 < magnitude < 1e-100 else 1.0


def run(source, result):
    config = source.config
    if not 1 <= config.max_points <= MAX_POINTS:
        raise HTTPException(422, 'Agreement display samples support max_points between 1 and 20000.')
    base = f'SELECT {e.finite(config.x)} AS a,{e.finite(config.y)} AS b FROM ({source.sql})'
    complete = f'SELECT a,b FROM ({base}) WHERE a IS NOT NULL AND b IS NOT NULL'
    # Sum first when finite (retains subnormal pairs); half-sum only when the
    # sum would overflow. Dividing each tiny input first can turn both into zero.
    midpoint = 'CASE WHEN isfinite(a+b) THEN (a+b)/2 ELSE a/2+b/2 END'
    derived = f'SELECT a,b,{midpoint} AS mean,b-a AS d FROM ({complete})'
    info = source.rows(f'''SELECT count(*) AS n,max(greatest(abs(a),abs(b))) AS input_scale,
        max(abs(mean)) AS mean_scale,max(abs(d)) FILTER(WHERE isfinite(d)) AS finite_diff_scale,
        count(*) FILTER(WHERE NOT isfinite(d)) AS overflow_difference_rows FROM ({derived})''')[0]
    n = info['n']
    if n < 2:
        raise HTTPException(422, 'Bland–Altman agreement requires at least two finite matched measurement pairs.')
    if config.point_mode == 'full' and n > MAX_POINTS:
        raise HTTPException(422, 'All-pairs agreement display supports at most 20000 points. Select sample mode for bounded display; full-population statistics remain available.')
    scale = (info['input_scale'] if info['overflow_difference_rows'] else info['finite_diff_scale']) or 1.0
    z = f'CASE WHEN isfinite(d) THEN d/{e.literal(scale)} ELSE b/{e.literal(scale)}-a/{e.literal(scale)} END'
    normalized = f'SELECT a,b,mean,d,{z} AS z FROM ({derived})'
    moments = source.rows(f'''SELECT avg(z) AS bias_z,stddev_samp(z) AS sd_z,
        count(*) FILTER(WHERE d!=0 AND z=0) AS precision_limited_rows FROM ({normalized})''')[0]
    residual = 0.0
    if moments['precision_limited_rows']:
        # Only the rare normalized-underflow subset needs another scalar scan.
        # Sum these tiny finite differences before dividing by N, so individually
        # subnormal contributions are not lost a second time by early division.
        residual = source.rows(f'SELECT fsum(d) AS residual_sum FROM ({normalized}) WHERE isfinite(d) AND d!=0 AND z=0')[0]['residual_sum'] or 0.0
    x_scale = _display_scale(info['mean_scale'] or 1.0)
    y_scale = _display_scale(scale)
    with localcontext() as context:
        context.prec = 50
        bias = _decimal(moments['bias_z'])*_decimal(scale)
        if moments['precision_limited_rows']:
            bias += _decimal(residual)/Decimal(n)
        sd = _decimal(moments['sd_z'])*_decimal(scale)
        lower, upper = bias-Decimal('1.96')*sd, bias+Decimal('1.96')*sd
        quantities = {key: _number(value) for key, value in (('bias', bias), ('sd', sd), ('lower', lower), ('upper', upper))}
        references = {key+'_coordinate': float(value/_decimal(y_scale)) for key, value in (('bias', bias), ('lower', lower), ('upper', upper))}
    size = n if config.point_mode == 'full' else min(n, config.max_points)
    sampled = size < n
    if sampled:
        # Streaming position sampling uses O(k) Python state and no N-row random
        # priority sort. A single scan thread keeps the physical order stable for
        # repeated reads of the same source/backend/seed, not across backends.
        source.connection.execute('SET threads=1')
        positions = ','.join(str(value) for value in indices(n, size))
        rows = source.rows(f'SELECT * FROM (SELECT *,row_number() OVER ()-1 AS _agreement_row FROM ({normalized})) WHERE _agreement_row IN ({positions}) ORDER BY _agreement_row')
    else:
        rows = source.rows(f'SELECT * FROM ({normalized}) LIMIT {MAX_POINTS}')
    data, choices = [], []
    for row in rows:
        with localcontext() as context:
            context.prec = 50
            mean = _number(_decimal(row['mean']))
            difference = _number(_decimal(row['d'])) if row['d'] is not None and math.isfinite(row['d']) else _number(_decimal(row['z'])*_decimal(scale))
        data.append({'x': row['mean']/x_scale, 'y': row['z']*(scale/y_scale),
                     'a': row['a'], 'b': row['b'], 'mean': mean['value'], 'difference': difference['value'],
                     'mean_text': mean['text'], 'difference_text': difference['text'],
                     'mean_status': mean['status'], 'difference_status': difference['status']})
        choices.append(selection(f'{config.x}: {row["a"]} · {config.y}: {row["b"]} · selects every matching projected pair',
                                 range_condition(config.x, row['a'], row['a']), range_condition(config.y, row['b'], row['b'])))
    projection_warning = None
    for name in (config.x, config.y):
        dtype = source.columns[name].upper()
        if dtype.startswith(('DECIMAL', 'NUMERIC', 'HUGEINT', 'UHUGEINT')) or 'INT' in dtype and info['input_scale'] >= 2**53:
            projection_warning = 'Measurements and pair selections use finite float64 projections; distinct original Decimal or large integer pairs may merge and all matching projected pairs are selected.'
    precision_warning = None
    if moments['precision_limited_rows']:
        precision_warning = 'Extreme dynamic range underflowed normalized nonzero differences; their finite summed residue is restored to bias, but normalized SD remains precision-limited. Full-row counts are retained; arbitrary-precision cancellation is not claimed.'
    agreement = {'source_rows': result['source_rows'], 'valid_rows': n, 'excluded_rows': result['source_rows']-n,
                 'displayed_rows': len(data), 'point_mode': config.point_mode, 'max_points': config.max_points,
                 'render_limit': MAX_POINTS, 'display_sampling': {'strategy': 'uniform_complete_pair_positions' if sampled else 'all_valid_pairs',
                     'seed': 42 if sampled else None, 'selected_rows': len(data), 'population_rows': n,
                     'reproducibility': 'same physical source, backend, row order and seed'},
                 'moment_cohort': 'all finite projected measurement pairs', 'difference_definition': 'B - A',
                 'loa_multiplier': 1.96, 'loa_definition': 'classical descriptive 95% limits of agreement; not confidence intervals',
                 'x_coordinate_scale': x_scale, 'y_coordinate_scale': y_scale, 'coordinate_units': 'measurement units',
                 'moment_scale': scale, 'overflow_difference_rows': info['overflow_difference_rows'],
                 'precision_limited_rows': moments['precision_limited_rows'], 'numeric_precision_warning': precision_warning,
                 'projection_warning': projection_warning, 'selection_scope': 'all_matching_projected_pairs', 'derived_brush': False,
                 'assumptions': 'One matched subject per row, compatible measurement units, independent subjects and approximately normal differences; repeated measurements need a different model.',
                 'numeric_statuses': {key: value['status'] for key, value in quantities.items()}, **references}
    for key, value in quantities.items():
        agreement[key] = value['value']
        agreement[key+'_text'] = value['text']
    result.update(data=data, selections=choices, agreement=agreement, point_mode=config.point_mode,
                  displayed_rows=len(data), truncated=sampled, x_axis_type='value', y_axis_type='value',
                  x_label=f'Mean of {config.x} and {config.y}'+(f' (measurement units × {x_scale:.6g})' if x_scale != 1 else ''),
                  y_label=f'{config.y} − {config.x}'+(f' (measurement units × {y_scale:.6g})' if y_scale != 1 else ''))
    result['note'] = result.get('note', '') + f' · Bland–Altman: B−A, full {n}-pair bias/sample SD/classical 95% limits of agreement (not confidence intervals) · {len(data)} displayed pairs; summary cohort is unchanged · Matched subjects and compatible units required; normal independent differences assumed · Point selection matches all original projected A/B pairs; derived-axis brushing disabled'
    for warning in (projection_warning, precision_warning):
        if warning:
            result['note'] += ' · '+warning
    return result
