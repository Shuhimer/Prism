"""Bounded native descriptive aggregates with one output row per selected column."""
from ... import engine as e


SCALAR_BATCH_COLUMNS = 48
GROUPED_BATCH_COLUMNS = 512
GROUPED_BATCH_CELLS = 262_144
SAMPLE_FRAME_COLUMNS = 512
SAMPLE_FRAME_CELLS = 2_000_000
QUANTILES = ('25%', '50%', '75%')
STATISTICS = ('count', 'unique', 'mean', 'std', 'min', *QUANTILES, 'max', 'skewness')


def _aggregates(value, numeric, approximate):
    count = f'count({value})'
    distinct = f'least(approx_count_distinct({value}), {count})' if approximate else f'count(DISTINCT {value})'
    terms = {'count': count, 'unique': distinct, 'min': f'min({value})', 'max': f'max({value})'}
    if numeric:
        quantile = 'approx_quantile' if approximate else 'quantile_cont'
        terms.update(mean=f'avg({value})', std=f'stddev_samp({value})',
                     quartiles=f'{quantile}({value}, [0.25, 0.50, 0.75])', skewness=f'skewness({value})')
    return terms


def sample(connection, source, columns, request, profile):
    from .adaptive import prepare_sql

    name = '__prism_descriptive_row'
    names = {column.casefold() for column in columns}
    while name in names:
        name += '_'
    ordinal = e.ident(name)
    connection.execute('SET preserve_insertion_order=true')
    numbered = f'SELECT row_number() OVER () AS {ordinal} FROM {source}'
    query, selection = prepare_sql(connection, numbered, request, profile)
    if selection.selected == selection.eligible:
        return selection, None
    # Materialize the chosen row IDs once. Single-threaded, ordered Parquet
    # scans attach the same ordinals to each batch's projected values.
    connection.execute(f'CREATE TEMP TABLE prism_descriptive_sample AS {query}')
    return selection, ordinal


def _sampled_source(source, features, ordinal):
    if ordinal is None:
        return source
    projection = ','.join(e.ident(name) for name in features)
    numbered = f'SELECT {projection}, row_number() OVER () AS {ordinal} FROM {source}'
    return f'(SELECT {projection} FROM ({numbered}) WHERE {ordinal} IN (SELECT {ordinal} FROM prism_descriptive_sample))'


def _scalar(connection, source, columns, features, approximate, ordinal):
    for start in range(0, len(features), SCALAR_BATCH_COLUMNS):
        batch = features[start:start + SCALAR_BATCH_COLUMNS]
        terms = []
        keys = []
        for index, name in enumerate(batch):
            numeric = columns[name]['numeric']
            value = e.finite(name) if numeric else e.category(name)
            aggregates = _aggregates(value, numeric, approximate)
            terms.extend(f'{expression} AS {key}_{index}' for key, expression in aggregates.items())
            keys.append(aggregates.keys())
        batch_source = _sampled_source(source, batch, ordinal)
        record = e.rows(connection, f'SELECT {",".join(terms)} FROM {batch_source}')[0]
        for index, (name, column_keys) in enumerate(zip(batch, keys)):
            yield name, {key: record[f'{key}_{index}'] for key in column_keys}


def _grouped(connection, source, features, batch_size, numeric, ordinal):
    expression = e.finite if numeric else e.category
    aggregates = ','.join(f'{term} AS {e.ident(key)}' for key, term in _aggregates('v', numeric, False).items())
    for start in range(0, len(features), batch_size):
        batch = features[start:start + batch_size]
        aliases = {f'c{index}': name for index, name in enumerate(batch)}
        projection = ','.join(f'{expression(name)} AS {alias}' for alias, name in aliases.items())
        labels = ','.join(aliases)
        # One grouped distinct aggregate avoids allocating a hash table for each
        # column. Generated aliases work for quoted and case-sensitive labels.
        batch_source = _sampled_source(source, batch, ordinal)
        query = (f'SELECT label, {aggregates} FROM (SELECT {projection} FROM {batch_source}) '
                 f'UNPIVOT INCLUDE NULLS (v FOR label IN ({labels})) GROUP BY label')
        for record in e.rows(connection, query):
            yield aliases[record['label']], record


def summarize(connection, source, columns, features, population, *, ordinal=None):
    approximate = population > 100_000
    if len(features) > SCALAR_BATCH_COLUMNS:
        # These batches reference the same source inside one dedicated session.
        connection.execute('SET parquet_metadata_cache=true')
    batch_size = min(GROUPED_BATCH_COLUMNS, GROUPED_BATCH_CELLS // max(1, population))
    if len(features) > SCALAR_BATCH_COLUMNS and batch_size >= SCALAR_BATCH_COLUMNS:
        numeric = [name for name in features if columns[name]['numeric']]
        categorical = [name for name in features if not columns[name]['numeric']]
        stats = dict(_grouped(connection, source, numeric, batch_size, True, ordinal))
        stats.update(_grouped(connection, source, categorical, batch_size, False, ordinal))
    else:
        stats = dict(_scalar(connection, source, columns, features, approximate, ordinal))

    rows = []
    for name in features:
        # An empty scope produces no UNPIVOT groups. Retain every selected
        # column with the same zero counts and null statistics as scalar SQL.
        values = stats.get(name, {'count': 0, 'unique': 0})
        quartiles = values.get('quartiles') or (None, None, None)
        values.update(zip(QUANTILES, quartiles))
        row = {'column': name, 'dtype': columns[name]['dtype'], **{key: values.get(key) for key in STATISTICS}}
        row['missing'] = population - row['count']
        rows.append(row)
    return rows, approximate
