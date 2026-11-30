"""Compare full-population density2d queries over generated Parquet rows."""

import argparse
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import engine
from app.charts import ChartConfig
from app.features.visualization import finite_edges
from app.features.visualization.distributions import density2d
from app.features.visualization.source import Source


def compare(con, path, row_count, bins, repeats):
    config = ChartConfig(kind='density2d', x='a', y='b', bins=bins)
    sql = f'SELECT a, b FROM read_parquet({engine.literal(path)})'
    source = Source(con, sql, {'a': 'DOUBLE', 'b': 'DOUBLE'}, config)
    bucket = finite_edges.sql_bucket

    def linear_bucket(name, edges, literal, **_kwargs):
        return bucket(name, edges, literal)

    def measure():
        start = perf_counter()
        result = density2d(source, {'source_rows': row_count})
        return result, perf_counter() - start

    baseline = []
    optimized = []
    for repeat in range(repeats):
        if repeat % 2 == 0:
            with patch.object(finite_edges, 'sql_bucket', linear_bucket):
                expected, linear_seconds = measure()
            actual, balanced_seconds = measure()
        else:
            actual, balanced_seconds = measure()
            with patch.object(finite_edges, 'sql_bucket', linear_bucket):
                expected, linear_seconds = measure()
        assert actual == expected
        baseline.append(linear_seconds)
        optimized.append(balanced_seconds)

    return {
        'bins': bins,
        'rows': row_count,
        'valid_rows': actual['density2d']['valid_rows'],
        'occupied_cells': len(actual['data']),
        'linear_seconds': baseline,
        'balanced_seconds': optimized,
        'median_speedup': median(baseline) / median(optimized),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=10_000_000)
    parser.add_argument('--bins', type=int, nargs='+', default=[15, 60])
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if args.rows < 1 or args.repeats < 1 or any(not 5 <= bins <= 60 for bins in args.bins):
        parser.error('Use positive row and repeat counts and 5–60 bins.')

    with TemporaryDirectory(prefix='density2d-benchmark-') as directory, duckdb.connect(
        config={'threads': 2, 'memory_limit': '256MB', 'preserve_insertion_order': False}
    ) as con:
        path = Path(directory) / 'coordinates.parquet'
        con.execute(f"""COPY (
            SELECT CASE WHEN i % 23 <> 0 THEN (i % 10003) / 12.3 END AS a,
                   CASE WHEN i % 47 <> 0 THEN ((i * 12349) % 99991) / 3.721
                        ELSE 'Infinity'::DOUBLE END AS b
            FROM range(1, {args.rows + 1}) AS rows(i)
        ) TO {engine.literal(path)} (FORMAT PARQUET)""")
        results = [compare(con, path, args.rows, bins, args.repeats) for bins in args.bins]
    print(json.dumps({'duckdb': duckdb.__version__, 'results': results}, indent=2))


if __name__ == '__main__':
    main()
