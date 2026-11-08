"""Full bounded task intervals with native-time identity and exact duration ticks."""
from collections import Counter

from fastapi import HTTPException

from ... import engine as e
from ...charts import display_categories, selection, value_condition
from ..analytics.categorical import allowed_dtype

MAX_INTERVALS = 2000
MAX_JS_MILLISECONDS = 8640000000000000


def _duration_text(nanoseconds):
    for amount, unit in ((86400000000000, 'days'), (3600000000000, 'hours'), (60000000000, 'minutes'),
                         (1000000000, 'seconds'), (1000000, 'milliseconds'), (1000, 'microseconds')):
        if nanoseconds and nanoseconds % amount == 0:
            return f'{nanoseconds//amount} {unit}'
    return f'{nanoseconds} nanoseconds'


def run(source, result):
    c = source.config
    resource = getattr(c, 'resource', '')
    for name in (c.x, c.y):
        if name not in source.columns or not e.temporal(source.columns[name]):
            raise HTTPException(422, 'Gantt start and end must be typed date/timestamp columns.')
    for name in [c.group, *([resource] if resource else [])]:
        if name not in source.columns or not allowed_dtype(source.columns[name]):
            raise HTTPException(422, 'Gantt task/resource labels must use existing scalar text, boolean or numeric-code columns.')
    n = source.rows(f'SELECT count(*) AS n FROM ({source.sql})')[0]['n']
    if n > MAX_INTERVALS:
        raise HTTPException(422, 'Gantt supports at most 2000 full intervals. Filter the task/resource or time range; no latest or random subset is hidden.')
    if not n:
        raise HTTPException(422, 'No task intervals match the current filters.')
    start, end = e.ident(c.x), e.ident(c.y)
    start_coord, end_coord = e.coordinate(c.x, source.columns[c.x]), e.coordinate(c.y, source.columns[c.y])
    invalid = source.rows(f'''SELECT count(*) FILTER(WHERE {start_coord} IS NULL OR {end_coord} IS NULL) AS missing,
        count(*) FILTER(WHERE abs({start_coord})>{MAX_JS_MILLISECONDS} OR abs({end_coord})>{MAX_JS_MILLISECONDS}) AS outside
        FROM ({source.sql})''')[0]
    if invalid['missing']:
        raise HTTPException(422, f'Missing or nonfinite endpoint in {invalid["missing"]} task intervals. Fix or filter those rows; ongoing endpoints are not filled with the current time.')
    if invalid['outside']:
        raise HTTPException(422, 'A task endpoint is outside the supported finite browser time range. Filter or prepare a supported time range.')
    types = source.connection.execute(f'DESCRIBE SELECT {start} AS start_value,{end} AS end_value FROM ({source.sql})').fetchall()
    units = [1 if row[1].upper() == 'TIMESTAMP_NS' else 1000 for row in types]
    tick = lambda column, unit: f'CAST({"epoch_ns" if unit == 1 else "epoch_us"}({column}) AS VARCHAR)'
    resource_sql = e.category(resource) if resource else 'NULL::VARCHAR'
    rows = source.rows(f'''SELECT CAST({start} AS VARCHAR) AS start_native,CAST({end} AS VARCHAR) AS end_native,
        {tick(start, units[0])} AS start_ticks,{tick(end, units[1])} AS end_ticks,
        {e.category(c.group)} AS task_value,{resource_sql} AS resource_value
        FROM ({source.sql}) ORDER BY {start},{end},{e.category(c.group)} NULLS FIRST,{resource_sql} NULLS FIRST
        LIMIT {MAX_INTERVALS+1}''')
    if len(rows) > MAX_INTERVALS:
        raise HTTPException(422, 'Gantt supports at most 2000 full intervals. Filter the source.')
    # Integer nanosecond reconstruction avoids both float ties and implicit
    # mixed TIMESTAMP_NS/TIMESTAMP casts that can truncate before comparison.
    for row in rows:
        row['start_ns'] = int(row['start_ticks'])*units[0]
        row['end_ns'] = int(row['end_ticks'])*units[1]
    reversed_rows = sum(row['end_ns'] < row['start_ns'] for row in rows)
    if reversed_rows:
        raise HTTPException(422, f'Native end precedes start in {reversed_rows} task intervals. Fix or filter the reversed endpoints; intervals are never silently repaired.')
    if any(max(abs(row['start_ns']), abs(row['end_ns'])) > MAX_JS_MILLISECONDS*1000000 for row in rows):
        raise HTTPException(422, 'A native task endpoint is outside the supported browser time range.')
    identity = lambda row: (row['task_value'], row['start_native'], row['end_native'], row['resource_value'])
    counts = Counter(identity(row) for row in rows)
    data, choices = [], []
    for lane, row in enumerate(rows):
        a, b = row['start_ns']/1000000, row['end_ns']/1000000
        duration = row['end_ns']-row['start_ns']
        milestone = duration == 0
        data.append({'x': a, 'x_end': b, 'start': a, 'end': b, 'lane': lane,
                     'label': row['task_value'], 'task_value': row['task_value'],
                     'start_native': row['start_native'], 'end_native': row['end_native'],
                     'resource': row['resource_value'], 'resource_value': row['resource_value'],
                     'milestone': milestone, 'coordinate_collapsed': not milestone and a == b,
                     'duration_ns_text': str(duration), 'duration_ms': duration/1000000,
                     'duration_text': _duration_text(duration), 'matching_tuple_rows': counts[identity(row)]})
        conditions = [value_condition(c.x, row['start_native']), value_condition(c.y, row['end_native']), value_condition(c.group, row['task_value'])]
        if resource:
            conditions.append(value_condition(resource, row['resource_value']))
        choices.append(selection(f'Task {row["task_value"]}: {row["start_native"]} → {row["end_native"]}; selects all matching native tuples', *conditions))
    display_categories({'data': data})
    if resource:
        labels = [{'label': row['resource_value']} for row in data]
        display_categories({'data': labels})
        for row, label in zip(data, labels):
            row['resource'] = label['label']
    # A DATE is a UTC calendar boundary in existing charts. Preserve that day
    # even when the other endpoint has timestamp precision.
    date_endpoint = source.columns[c.x].upper() == 'DATE' or source.columns[c.y].upper() == 'DATE'
    zone = 'UTC' if date_endpoint else c.time_zone
    result.update(data=data, selections=choices, source_rows=n, x_axis_type='time', y_axis_type='category',
                  x_label='Time', y_label=c.group, time_zone=zone,
                  gantt={'source_rows': n, 'valid_rows': len(data), 'displayed_rows': len(data), 'excluded_rows': 0,
                         'interval_limit': MAX_INTERVALS, 'lane_count': len(data), 'resource_column': resource,
                         'role_names': {'start': c.x, 'end': c.y, 'task': c.group, 'resource': resource},
                         'time_zone': zone, 'requested_time_zone': c.time_zone,
                         'date_display_policy': 'Either DATE endpoint forces effective UTC; all-timestamp intervals use the requested zone.',
                         'milestone_count': sum(row['milestone'] for row in data),
                         'collapsed_count': sum(row['coordinate_collapsed'] for row in data),
                         'duplicate_selection': 'all_matching_native_tuples', 'overlap_brush': False,
                         'display_policy': 'all_bounded_intervals', 'duration_unit': 'nanoseconds',
                         'duration_definition': 'Elapsed native instant difference, not business/calendar working time',
                         'coordinate_type': 'epoch_milliseconds_float64', 'native_identity': 'lossless server CAST VARCHAR membership',
                         'precision_warning': 'Time geometry uses Float64 epoch milliseconds; native positive subcoordinate intervals remain non-milestones and exact nanosecond durations/native endpoint strings are preserved.',
                         'lane_identity': 'display ordinal only, not a source row identifier',
                         'validation_policy': 'Missing, nonfinite or reversed endpoints reject; no silent exclusion, current-time fill or repair'})
    result['note'] = f'All {n} bounded source intervals retained; each record has its own display lane · Native endpoint equality defines milestones; collapsed positive intervals remain distinct · Point selection matches all identical native task/start/end/resource tuples · No overlap brush, random sample or hidden latest subset · Display lane ordinal is not a source row ID'
    return result
