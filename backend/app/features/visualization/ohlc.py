"""Supplied single-series candles: validate globally, display latest valid window."""
from fastapi import HTTPException

from ... import engine as e
from ...charts import range_condition, selection

MAX_CANDLES = 20000


def run(source, result):
    config = source.config
    if not 1 <= config.max_points <= MAX_CANDLES:
        raise HTTPException(422, 'Maximum displayed candles must be between 1 and 20000.')
    time = e.coordinate(config.x, source.columns[config.x])
    roles = [(config.y, 'o'), (config.secondary_y, 'c'), (config.lower, 'l'), (config.upper, 'h')]
    measures = ','.join(f'{e.finite(name)} AS {alias}' for name, alias in roles)
    native_open, native_close, native_low, native_high = map(e.ident, (config.y, config.secondary_y, config.lower, config.upper))
    native_envelope = f'{native_low} <= least({native_open},{native_close}) AND greatest({native_open},{native_close}) <= {native_high}'
    native_direction = f"CASE WHEN {native_close}>{native_open} THEN 'up' WHEN {native_close}<{native_open} THEN 'down' ELSE 'flat' END"
    base = f'SELECT {time} AS x,CAST({e.ident(config.x)} AS VARCHAR) AS time_label,{measures},({native_envelope}) AS envelope_valid,{native_direction} AS native_direction FROM ({source.sql})'
    valid_time = 'x IS NOT NULL AND isfinite(x)'
    complete = 'o IS NOT NULL AND c IS NOT NULL AND l IS NOT NULL AND h IS NOT NULL'
    # Validate the supplied native envelope before float64 rendering can merge
    # neighboring Decimal/large-integer prices and conceal an invalid bound.
    envelope = 'envelope_valid'
    valid = f'{valid_time} AND {complete} AND {envelope}'
    # Same projected coordinate covers duplicate native timestamps as well as
    # distinct native instants collapsing into the shared float64 time axis.
    # Check all finite times, even rows with invalid prices or outside the window.
    duplicates = source.rows(f'SELECT x FROM ({base}) WHERE {valid_time} GROUP BY x HAVING count(*)>1 LIMIT 1')
    if duplicates:
        raise HTTPException(422, 'Duplicate timestamps or projected time coordinate collisions: provide one coherent candle per unique time; no implicit asset merging or arbitrary tie-breaking is supported.')
    scales = ','.join(f'max(abs({alias})) FILTER(WHERE {valid}) AS scale_{alias}' for _, alias in roles)
    summary = source.rows(f'''SELECT count(*) AS n,
        count(*) FILTER(WHERE NOT ({valid_time})) AS missing_time,
        count(*) FILTER(WHERE {valid_time} AND NOT ({complete})) AS missing_or_nonfinite_prices,
        count(*) FILTER(WHERE {valid_time} AND {complete} AND NOT ({envelope})) AS invalid_envelope,
        count(*) FILTER(WHERE {valid}) AS valid_rows,{scales}
        FROM ({base})''')[0]
    if not summary['valid_rows']:
        raise HTTPException(422, 'No valid supplied candles remain after excluding missing/nonfinite time or prices and invalid OHLC envelopes.')
    rows = source.rows(f'SELECT * FROM (SELECT x,time_label,o,c,l,h,native_direction FROM ({base}) WHERE {valid} ORDER BY x DESC LIMIT {config.max_points}) ORDER BY x')
    projection_warning = None
    for name, alias in roles:
        dtype = source.columns[name].upper()
        scale = summary['scale_'+alias]
        if dtype.startswith(('DECIMAL', 'NUMERIC', 'HUGEINT', 'UHUGEINT')) or 'INT' in dtype and scale >= 2**53:
            projection_warning = 'Prices use finite float64 projections; Decimal or large integer values may lose original precision. Time coordinates and selections use epoch-millisecond float64 projections.'
    data, choices = [], []
    for row in rows:
        direction = row['native_direction']
        data.append({'x': row['x'], 'label': row['time_label'], 'open': row['o'], 'close': row['c'],
                     'low': row['l'], 'high': row['h'], 'values': [row['o'], row['c'], row['l'], row['h']],
                     'direction': direction})
        choices.append(selection(f'{config.x}: {row["time_label"]} · {direction}', range_condition(config.x, row['x'], row['x'])))
    zone = 'UTC' if source.columns[config.x] == 'DATE' else config.time_zone
    excluded = summary['n']-summary['valid_rows']
    older = summary['valid_rows']-len(data)
    exclusions = {key: summary[key] for key in ('missing_time', 'missing_or_nonfinite_prices', 'invalid_envelope')}
    result.update(data=data, selections=choices, x_axis_type='time', y_axis_type='value', x_label=config.x, y_label='OHLC', time_zone=zone,
                  ohlc={'source_rows': summary['n'], 'valid_rows': summary['valid_rows'], 'excluded_rows': excluded,
                        'displayed_rows': len(data), 'older_valid_rows': older,
                        'window_start': data[0]['x'], 'window_end': data[-1]['x'],
                        'window_start_label': data[0]['label'], 'window_end_label': data[-1]['label'],
                        'exclusions': exclusions, 'time_zone': zone, 'coordinate_type': 'epoch_milliseconds_float64',
                        'price_coordinate_type': 'float64', 'projection_warning': projection_warning,
                        'window_mode': 'latest_valid', 'max_points': config.max_points,
                        'direction_basis': 'native_prices',
                        'roles': {'time': config.x, 'open': config.y, 'close': config.secondary_y, 'low': config.lower, 'high': config.upper},
                        'envelope_rule': 'low <= min(open,close) <= max(open,close) <= high',
                        'selection_scope': 'time_coordinate_only', 'duplicates_policy': 'reject across all finite source times before windowing'})
    result['note'] = result.get('note', '') + f' · Supplied single-series OHLC; no implicit buckets or asset merging · Latest {len(data)} valid candles; {older} older valid candles omitted from display · Full-source validation; {excluded} excluded rows by recorded cause · Direction follows native prices even if projected prices tie · Time-only selections use the same epoch-millisecond float64 coordinate'
    if projection_warning:
        result['note'] += ' · '+projection_warning
    return result
