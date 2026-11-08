"""Bounded rank trajectories over full native period/entity aggregates."""
from collections import Counter
from decimal import Decimal, localcontext
import math
import re

from fastapi import HTTPException

from ... import engine as e
from ...charts import display_categories, range_condition, selection, value_condition

ENTITY_LIMIT = 20
PERIOD_LIMIT = 500
CELL_LIMIT = 10000


def _limit_probe(source, base, field, limit, message):
    proof = source.rows(f'SELECT DISTINCT {field} FROM (SELECT {field} FROM ({base}) WHERE x IS NOT NULL LIMIT 1000) LIMIT {limit+1}')
    if len(proof) > limit:
        raise HTTPException(422, message)


def _render(value):
    if value is None:
        return None, None, 'missing'
    raw = float(value)
    status = 'overflow' if not math.isfinite(raw) else 'underflow' if raw == 0 and value != 0 else 'finite'
    return None if status == 'overflow' else raw, format(value, 'f'), status


def run(source, result):
    c = source.config
    if c.metric is not None:
        raise HTTPException(422, 'Bump currently ranks raw numeric column aggregates; materialize saved metric formulas before ranking.')
    order = getattr(c, 'rank_order', 'high')
    if order not in {'high', 'low'}:
        raise HTTPException(422, 'Rank order must be high or low.')
    temporal = e.temporal(source.columns[c.x])
    source.temporal, source.axis = temporal, 'time' if temporal else 'value'
    source.unit = c.time_unit
    if not temporal and c.time_unit != 'raw':
        raise HTTPException(422, 'Numeric periods use raw order; time buckets require typed dates/timestamps.')
    native_period = source.bucket() if temporal and c.time_unit != 'raw' else e.ident(c.x)
    coordinate = source.x() if temporal else e.finite(c.x)
    end = source.x_end() if temporal else coordinate
    # Signed numeric zero is one native period, despite different VARCHAR forms.
    period_label = f'CAST({native_period} AS VARCHAR)' if temporal else f"CASE WHEN {native_period}=0 THEN '0' ELSE CAST({native_period} AS VARCHAR) END"
    base = f'SELECT {native_period} AS native_p,{period_label} AS p,{coordinate} AS x,{end} AS x_end,{e.category(c.group)} AS g,{e.ident(c.y)} AS v,{e.finite(c.y)} AS f FROM ({source.sql})'
    entity_error = 'Bump supports at most 20 entities across the full filtered cohort. Filter entities explicitly; no hidden top-k or reranking is applied.'
    period_error = 'Bump supports at most 500 periods. Narrow the period range or use a coarser time grain; no hidden latest-period window is applied.'
    _limit_probe(source, base, 'g', ENTITY_LIMIT, entity_error)
    _limit_probe(source, base, 'p', PERIOD_LIMIT, period_error)
    entities = source.rows(f'SELECT g FROM ({base}) WHERE x IS NOT NULL GROUP BY g ORDER BY g NULLS FIRST LIMIT {ENTITY_LIMIT+1}')
    periods = source.rows(f'SELECT p,x,x_end FROM ({base}) WHERE x IS NOT NULL GROUP BY native_p,p,x,x_end ORDER BY native_p LIMIT {PERIOD_LIMIT+1}')
    if len(entities) > ENTITY_LIMIT:
        raise HTTPException(422, entity_error)
    if len(periods) > PERIOD_LIMIT:
        raise HTTPException(422, period_error)
    if not periods:
        raise HTTPException(422, 'No valid ordered periods remain for the bump chart.')
    seen = {}
    for period in periods:
        if period['x'] in seen and seen[period['x']] != period['p']:
            raise HTTPException(422, 'Native period coordinate precision collision: distinct periods share a Float64 display coordinate. Prepare a safe numeric period or coarser typed-time grain.')
        seen[period['x']] = period['p']
    if len(entities)*len(periods) > CELL_LIMIT:
        raise HTTPException(422, 'Bump supports at most 10000 period/entity cells. Filter the range or entities.')
    sql_type = source.connection.execute(f'DESCRIBE SELECT {e.ident(c.y)} FROM ({source.sql})').fetchone()[1].upper()
    decimal_match = re.match(r'DECIMAL\(\d+,\s*(\d+)\)', sql_type)
    exact = bool(decimal_match) or 'INT' in sql_type
    decimal_scale = int(decimal_match.group(1)) if decimal_match else 0
    needs_sum = c.aggregation in {'sum', 'mean'}
    float_scale = 1.0
    fields = ['p', 'g', 'count(*) AS source_count', 'count(f) AS n',
              'CAST(min(v) FILTER(WHERE f IS NOT NULL) AS VARCHAR) AS minimum',
              'CAST(max(v) FILTER(WHERE f IS NOT NULL) AS VARCHAR) AS maximum']
    if needs_sum and exact:
        coefficient = "CAST(replace(CAST(v AS VARCHAR),'.','') AS BIGNUM)" if decimal_match else 'CAST(v AS BIGNUM)'
        fields.append(f'CAST(sum({coefficient}) FILTER(WHERE f IS NOT NULL) AS VARCHAR) AS total_exact')
    elif needs_sum:
        float_scale = source.rows(f'SELECT max(abs(f)) AS scale FROM ({base}) WHERE x IS NOT NULL')[0]['scale'] or 1.0
        ratio = f'f/{e.literal(float_scale)}'
        fields.extend([f'fsum({ratio}) FILTER(WHERE f IS NOT NULL) AS total_normalized',
                       f'fsum(f) FILTER(WHERE f!=0 AND {ratio}=0) AS tiny_residue'])
    summaries = source.rows(f'SELECT {",".join(fields)} FROM ({base}) WHERE x IS NOT NULL GROUP BY p,g')
    middle = {}
    if c.aggregation == 'median':
        ranked = f'SELECT p,g,CAST(v AS VARCHAR) AS middle_text,f AS middle_float,row_number() OVER (PARTITION BY p,g ORDER BY v) AS rn,count(*) OVER (PARTITION BY p,g) AS n FROM ({base}) WHERE x IS NOT NULL AND f IS NOT NULL'
        rows = source.rows(f'SELECT p,g,middle_text,middle_float FROM ({ranked}) WHERE rn=(n+1)//2 OR rn=(n+2)//2')
        for row in rows:
            value = Decimal(row['middle_text']) if exact else Decimal.from_float(row['middle_float'])
            middle.setdefault((row['p'], row['g']), []).append(value)
    values, aggregate = {}, {}
    with localcontext() as context:
        context.prec = 120
        for row in summaries:
            key = row['p'], row['g']
            aggregate[key] = row
            if not row['n']:
                values[key] = None
            elif c.aggregation == 'count':
                values[key] = Decimal(row['n'])
            elif c.aggregation in {'min', 'max'}:
                values[key] = Decimal(row['minimum' if c.aggregation == 'min' else 'maximum'])
            elif c.aggregation == 'median':
                items = middle[key]
                values[key] = sum(items)/len(items)
            elif needs_sum:
                if exact:
                    total = Decimal(row['total_exact']).scaleb(-decimal_scale)
                else:
                    total = Decimal.from_float(row['total_normalized'])*Decimal.from_float(float_scale)+Decimal.from_float(row['tiny_residue'] or 0.0)
                values[key] = total/row['n'] if c.aggregation == 'mean' else total
            else:
                raise HTTPException(422, 'Unsupported bump aggregation.')
    data, choices, period_receipts = [], [], []
    x_magnitude = max(abs(period['x']) for period in periods)
    x_scale = x_magnitude if not temporal and (x_magnitude > 1e100 or 0 < x_magnitude < 1e-100) else 1.0
    for period in periods:
        available = [(entity['g'], values.get((period['p'], entity['g']))) for entity in entities]
        available = [(entity, value) for entity, value in available if value is not None]
        ordered = sorted(available, key=lambda item: item[1], reverse=order == 'high')
        ties = Counter(value for _, value in ordered)
        ranks = {}
        previous = None
        rank = 0
        for index, (entity, value) in enumerate(ordered, 1):
            if index == 1 or value != previous:
                rank = index
            ranks[entity] = rank
            previous = value
        period_receipts.append({'label': period['p'], 'x': period['x']/x_scale, 'original_x': period['x'],
                                'x_end': period['x_end']/x_scale, 'participant_count': len(available)})
        for entity in entities:
            g = entity['g']
            stats = aggregate.get((period['p'], g), {'source_count': 0, 'n': 0})
            native_value = values.get((period['p'], g))
            raw, text, status = _render(native_value)
            data.append({'x': period['x']/x_scale, 'x_end': period['x_end']/x_scale,
                         'original_x': period['x'], 'original_x_end': period['x_end'], 'label': period['p'],
                         'group': g, 'entity_value': g, 'value': raw, 'value_text': text, 'value_status': status,
                         'rank': ranks.get(g), 'count': stats['n'], 'source_count': stats['source_count'],
                         'excluded_rows': stats['source_count']-stats['n'], 'tie_count': ties[native_value] if native_value is not None else 0,
                         'participant_count': len(available), 'missing': native_value is None})
            choice = range_condition(c.x, period['x'], period['x_end'], not(temporal and c.time_unit != 'raw'))
            choices.append(selection(f'{c.x}: {period["p"]} · {c.group}: {g} · selects all period/entity source rows', choice, value_condition(c.group, g)))
    eligible = sum(row['n'] for row in summaries)
    period_rows = sum(row['source_count'] for row in summaries)
    # Unify NULL/literal entity display across both gap rows and legend metadata;
    # raw entity identities and predicates have already been preserved.
    legend = [{'group': entity['g'], 'entity_value': entity['g']} for entity in entities]
    display_categories({'data': data+legend})
    result.update(data=data, selections=choices, x_axis_type='time' if temporal else 'value', y_axis_type='value',
                  x_label=c.x+(f' (period units × {x_scale:.6g})' if x_scale != 1 else ''), y_label='Rank (1 is best)',
                  time_zone=source.zone, time_unit=c.time_unit,
                  bump={'rank_order': order, 'tie_method': 'competition', 'aggregation': c.aggregation,
                        'entity_count': len(entities), 'period_count': len(periods), 'cell_count': len(data),
                        'entity_limit': ENTITY_LIMIT, 'period_limit': PERIOD_LIMIT, 'cell_limit': CELL_LIMIT,
                        'source_rows': result['source_rows'], 'eligible_rows': eligible,
                        'excluded_period_rows': result['source_rows']-period_rows, 'excluded_metric_rows': period_rows-eligible,
                        'entities': legend, 'periods': period_receipts, 'period_axis_type': 'time' if temporal else 'value',
                        'x_coordinate_scale': x_scale, 'display_policy': 'all_bounded_periods',
                        'ranking_cohort': 'all eligible entities within each full filtered period',
                        'selection_scope': 'all_original_period_entity_rows', 'rank_brush': False, 'time_brush': temporal,
                        'numeric_policy': 'Native BIGNUM integer/Decimal coefficients and 120-digit bounded summary arithmetic before ranking' if exact else 'Native floating values; compensated scaled sums and bounded Decimal comparisons. Floating aggregation is not arbitrary-precision arithmetic.',
                        'projection_warning': 'Displayed float values can merge or overflow; ranks and original-unit value_text are computed before display conversion.' if exact else 'Floating aggregates and displayed coordinates retain ordinary floating-point rounding; original-unit text and value statuses are preserved.',
                        'missing_policy': 'Absent or metric-invalid entity periods have null rank, not zero or last place.'})
    result['note'] = result.get('note', '')+' · Full filtered period/entity aggregation; competition ties (1,1,3); rank 1 is best · All bounded periods and entities shown; no hidden latest window or top-k · Missing ranks are gaps · Point selection uses original period AND entity, including excluded metric rows; rank-axis brushing disabled · Aggregate value_text precedes display float rounding'
    return result
