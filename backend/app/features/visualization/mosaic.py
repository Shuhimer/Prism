"""Full-population mosaic areas from bounded native categorical frequencies."""
from fastapi import HTTPException

from ... import engine as e
from ...charts import selection, value_condition

MAX_LEVELS = 20


def run(source, result):
    config = source.config
    names = [config.x, config.group]
    predicates = []
    for name in names:
        column = e.ident(name)
        predicates.append(f'{column} IS NOT NULL')
        if e.numeric(source.columns[name]):
            predicates.append(f'isfinite({column})')
    where = ' AND '.join(predicates)
    original = f'({source.sql}) AS mosaic_input'
    levels = []
    for name in names:
        # Group/order native values, casting only their bounded display/filter
        # identity. Never route Decimal/HUGEINT category keys through DOUBLE.
        column = e.ident(name)
        values = source.rows(f'SELECT CAST({column} AS VARCHAR) AS label FROM {original} WHERE {where} GROUP BY {column} ORDER BY {column} LIMIT {MAX_LEVELS+1}')
        if len(values) > MAX_LEVELS:
            raise HTTPException(422, 'Mosaic charts support at most 20 observed levels per categorical axis. Filter either category; levels are never merged into Other.')
        if not values:
            raise HTTPException(422, 'Mosaic charts require at least one complete valid category pair.')
        levels.append([row['label'] for row in values])
    first, second = map(e.ident, names)
    observed = source.rows(f'SELECT CAST({first} AS VARCHAR) AS a,CAST({second} AS VARCHAR) AS b,count(*) AS n FROM {original} WHERE {where} GROUP BY {first},{second} LIMIT {MAX_LEVELS**2+1}')
    if len(observed) > MAX_LEVELS**2:
        raise HTTPException(422, 'Mosaic output exceeds 400 cells.')
    counts = {(row['a'], row['b']): row['n'] for row in observed}
    row_labels, column_labels = levels
    row_totals = [sum(counts.get((a, b), 0) for b in column_labels) for a in row_labels]
    column_totals = [sum(counts.get((a, b), 0) for a in row_labels) for b in column_labels]
    n = sum(row_totals)
    data, choices = [], []
    x_count = 0
    for i, a in enumerate(row_labels):
        x0 = x_count/n
        x_count += row_totals[i]
        x1 = 1.0 if i == len(row_labels)-1 else x_count/n
        y_count = 0
        for j, b in enumerate(column_labels):
            count = counts.get((a, b), 0)
            y0 = y_count/row_totals[i]
            y_count += count
            y1 = 1.0 if j == len(column_labels)-1 else y_count/row_totals[i]
            data.append({'label': a, 'group': b, 'x0': x0, 'x1': x1, 'y0': y0, 'y1': y1,
                         'value': count, 'count': count, 'row_total': row_totals[i], 'column_total': column_totals[j],
                         'joint_fraction': count/n, 'row_fraction': count/row_totals[i],
                         'column_fraction': count/column_totals[j], 'zero_area': count == 0})
            choices.append(selection(f'{config.x}: {a} · {config.group}: {b} · {count}/{n}',
                                     value_condition(config.x, a), value_condition(config.group, b)))
    excluded = result['source_rows']-n
    result.update(data=data, selections=choices, x_axis_type='value', y_axis_type='value', x_label=config.x, y_label=config.group,
                  mosaic={'valid_rows': n, 'excluded_rows': excluded, 'row_labels': row_labels,
                          'column_labels': column_labels, 'row_totals': row_totals, 'column_totals': column_totals,
                          'category_limit': MAX_LEVELS, 'pair_policy': 'complete', 'area_definition': 'count/N',
                          'coordinate_type': 'normalized_fraction', 'category_identity': 'native value represented as lossless VARCHAR',
                          'missing_policy': 'Exclude NULL and nonfinite numeric pairs; retain blank and literal labels.',
                          'zero_cells': 'Included in data and selections; no visible area.'})
    result['note'] = result.get('note', '') + ' · Full filtered complete-pair population · Width = first-category marginal proportion; height = second-category conditional proportion; tile area = count/N · NULL/nonfinite pairs excluded; blanks retained · Zero cells remain in the data table · Click selects both native category conditions'
    return result
