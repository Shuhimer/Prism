"""Rare numeric-profile recovery using bounded native moments, never raw rows."""
from decimal import Decimal, localcontext
import math
from ... import engine as e


def needs_recovery(stats, items):
    for i, (_, dtype) in enumerate(items):
        if not e.numeric(dtype) or not stats.get(f'n{i}'):
            continue
        if stats.get(f'a{i}') is None or stats.get(f'd{i}') is None:
            return True
        if stats[f'n{i}'] > 1 and (stats.get(f's{i}') is None or
                stats.get(f's{i}') == 0 and stats.get(f'l{i}') != stats.get(f'h{i}')):
            return True
    return False


def _put(result, key, value, *, empty='empty'):
    if value is None:
        result.update({key: None, key + '_status': empty, key + '_text': None})
        return
    value = value if isinstance(value, Decimal) else Decimal.from_float(float(value))
    number = float(value)
    status = 'overflow' if not math.isfinite(number) else 'underflow' if number == 0 and value != 0 else 'finite'
    result.update({key: number if status == 'finite' else None, key + '_status': status,
                   key + '_text': format(value, '.20g')})


def recover_chunk(connection, sql, items, approximate):
    """Use the existing grouped stable summary with one constant group per column.

    Only exceptional profile chunks enter this slower recovery. Counts/extrema and
    native normalized quantiles stay in SQL; at most one moment row per column is
    returned. Existing ordinary profiling remains unchanged.
    """
    from ..analytics.sql_mean_summary import collect
    terms = []
    for i, (name, dtype) in enumerate(items):
        col = e.ident(name)
        distinct = f'approx_count_distinct({col})' if approximate else f'count(DISTINCT {col})'
        terms.extend([f'count(*)-count({col}) AS m{i}', f'{distinct} AS u{i}'])
        if e.numeric(dtype):
            value = e.finite(name)
            terms.extend([f'count({value}) AS n{i}', f'min({value}) AS l{i}', f'max({value}) AS h{i}',
                          f'count(*) FILTER (WHERE {value} NOT IN (0,1)) AS b{i}',
                          (f'approx_count_distinct({value})' if approximate else f'count(DISTINCT {value})') + f' AS f{i}'])
    result = e.rows(connection, f'SELECT {",".join(terms)} FROM ({sql})')[0]
    for i, (name, dtype) in enumerate(items):
        if not e.numeric(dtype):
            continue
        value = e.finite(name)
        source = f'SELECT {value} AS "__value",1 AS "__group" FROM ({sql})'
        _, summaries = collect(connection, source, '__value', '__group')
        summary = summaries[0] if summaries else {'n': 0, 'mean': None, 'variance': None}
        with localcontext() as context:
            context.prec = 1600
            variance = summary.get('variance')
            _put(result, f'a{i}', summary.get('mean'))
            _put(result, f's{i}', variance.sqrt() if variance is not None else None,
                 empty='insufficient_observations' if summary['n'] else 'empty')
            scale = max(abs(result.get(f'l{i}') or 0), abs(result.get(f'h{i}') or 0)) or 1.0
            quantile = 'approx_quantile' if approximate else 'quantile_cont'
            median = connection.execute(f'SELECT {quantile}(({value})/{e.literal(scale)},0.5) FROM ({sql})').fetchone()[0]
            _put(result, f'd{i}', None if median is None else Decimal.from_float(median) * Decimal.from_float(scale))
    return result


def summary_column(stats, index, name, approximate):
    result = {'column': name, 'count': stats[f'n{index}'], 'mean': stats[f'a{index}'],
              'min': stats[f'l{index}'], 'max': stats[f'h{index}'], 'std': stats[f's{index}'],
              'std_ddof': 1, 'median': stats[f'd{index}'], 'median_approximate': approximate,
              'non_binary': stats[f'b{index}'], 'unique_finite': stats[f'f{index}'],
              'unique_approximate': approximate}
    if f'a{index}_status' in stats:
        result['statistics_recovery']='bounded_duckdb_numeric_moments'
    for prefix, label in [('a', 'mean'), ('s', 'std'), ('d', 'median')]:
        for suffix in ['status', 'text']:
            key = f'{prefix}{index}_{suffix}'
            if key in stats:
                result[f'{label}_{suffix}'] = stats[key]
    return result
