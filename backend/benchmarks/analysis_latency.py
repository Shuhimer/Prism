"""Compare selected backend paths against a Git revision on identical fixtures.

Run from any directory with the project's Python environment. Synthetic data is
created in a fresh temporary catalog and removed on exit. Timings exclude profile
registration and do not measure browser, network, queue, or cluster latency.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Lock
import time
import types

REPOSITORY = Path(__file__).resolve().parents[2]


def load_baseline(commit, name):
    path = 'backend/' + name.replace('.', '/') + '.py'
    source = subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=REPOSITORY, text=True)
    module = types.ModuleType(name + '_baseline')
    module.__package__ = name.rsplit('.', 1)[0]
    exec(compile(source, f'{commit}:{path}', 'exec'), module.__dict__)
    return module


@contextmanager
def counters():
    from app import engine, storage
    from app.infrastructure.persistence import sqlite
    originals = engine.rows, engine.session, storage.get, sqlite.sqlite3.connect
    counts = {'aggregate_sql': 0, 'duckdb_sessions': 0, 'storage_get': 0, 'sqlite_connections': 0}
    lock = Lock()

    def increment(key):
        with lock:
            counts[key] += 1

    def rows(*args, **kwargs):
        increment('aggregate_sql')
        return originals[0](*args, **kwargs)

    @contextmanager
    def session(*args, **kwargs):
        increment('duckdb_sessions')
        with originals[1](*args, **kwargs) as connection:
            yield connection

    def get(*args, **kwargs):
        increment('storage_get')
        return originals[2](*args, **kwargs)

    def connect(*args, **kwargs):
        increment('sqlite_connections')
        return originals[3](*args, **kwargs)

    engine.rows, engine.session, storage.get, sqlite.sqlite3.connect = rows, session, get, connect
    try:
        yield counts
    finally:
        engine.rows, engine.session, storage.get, sqlite.sqlite3.connect = originals


def measure(run, repeats, clear):
    samples, outputs = [], []
    for _ in range(repeats):
        clear()
        with counters() as count:
            started = time.perf_counter()
            result = run()
            elapsed = (time.perf_counter() - started) * 1000
        samples.append({'ms': round(elapsed, 3), **count})
        outputs.append(result)
    return {'median_ms': round(median(item['ms'] for item in samples), 3), 'samples': samples}, outputs


def compare(before, after, repeats, clear):
    """Alternate variant order to reduce bias from shared-runner load changes."""
    runs = {'baseline': before, 'current': after}
    samples = {name: [] for name in runs}
    outputs = {name: [] for name in runs}
    for repeat in range(repeats):
        order = ('baseline', 'current') if repeat % 2 == 0 else ('current', 'baseline')
        for name in order:
            measured, values = measure(runs[name], 1, clear)
            samples[name].extend(measured['samples'])
            outputs[name].extend(values)
    return tuple(({'median_ms': round(median(item['ms'] for item in samples[name]), 3),
                   'samples': samples[name]}, outputs[name]) for name in runs)


def relationships(commit, repeats, clear):
    import numpy as np
    import pandas as pd
    from app import execution, storage
    from app.charts import ChartConfig
    from app.features.relationships import execution as relations, service
    from app.features.relationships.schemas import Graph, Relationship, Key
    from app.query_models import RelatedFilter, CrossFilter, TableQuery

    random = np.random.default_rng(42)
    customers = storage.save('benchmark customers', pd.DataFrame({'key': range(1000), 'region': ['East', 'West'] * 500}))
    frame = pd.DataFrame(random.normal(size=(30000, 64)), columns=[f'value_{i:03}' for i in range(64)])
    frame['key'] = random.integers(0, 1000, 30000)
    orders = storage.save('benchmark orders', frame)
    graph = service.save(Graph(relationships=[Relationship(
        id='benchmark-customer-orders', source=customers['id'], target=orders['id'],
        keys=[Key(source='key', target='key')])]))
    filters = [RelatedFilter(dataset_id=customers['id'], filters=[CrossFilter(column='region', operator='in', values=['East'])])]
    spec = TableQuery(columns=['key', 'value_000'], limit=100, relationship_revision=graph.revision, related_filters=filters)
    chart = ChartConfig(kind='histogram', x='value_000', y='value_000', relationship_revision=graph.revision, related_filters=filters)
    previous = load_baseline(commit, 'app.features.relationships.execution')
    current = relations.plan
    reports = {}
    try:
        for label, run in [('table', lambda: execution.query(orders['id'], spec)), ('chart', lambda: execution.chart(orders['id'], chart))]:
            def using(plan):
                def request():
                    relations.plan = plan
                    return run()
                return request
            baseline_request, current_request = using(previous.plan), using(current)
            baseline_request()  # Warm shared imports and OS caches outside measurements.
            current_request()
            (before, first), (after, second) = compare(baseline_request, current_request, repeats, clear)
            fields = ['rows', 'total_rows', 'columns', 'column_types'] if label == 'table' else ['data', 'source_rows']
            assert [{key: value[key] for key in fields} for value in first] == [
                {key: value[key] for key in fields} for value in second]
            reports[label] = {'baseline': before, 'current': after, 'identical_data': True}
    finally:
        relations.plan = current
    return reports


def run(args, commit):
    import numpy as np
    import pandas as pd
    from app import engine, storage
    from app.analysis import AnalysisConfig
    from app.features.analytics import feature_candidates, preflight

    previous_candidates = load_baseline(commit, 'app.features.analytics.feature_candidates')
    previous_preflight = load_baseline(commit, 'app.features.analytics.preflight')
    # The recommendation module imports scan at module load. Bind it to the
    # baseline implementation too, rather than accidentally timing live code.
    previous_candidates.scan = previous_preflight.scan

    def clear():
        for module in (preflight, previous_preflight):
            with module._cache_lock:
                module._cache.clear()

    report = {
        'baseline_commit': commit, 'repetitions': args.repetitions,
        'runtime': {key: os.getenv(key) for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'POLARS_MAX_THREADS')},
        'notes': [
            'Only the changed recommendation/preflight/relationship modules are loaded from baseline; common runtime and dependencies are shared.',
            'Each pair uses the same immutable synthetic fixture. Registration is excluded from request timing.',
            'Aggregate TTL cache is cleared before each operation; OS/Parquet caches are not flushed.',
            'Baseline/current runs are interleaved and their order alternates; other workloads may share the runner.',
            'Local server measurements only, not browser/network/cluster or a 100-million-row performance guarantee.',
        ], 'fixtures': [],
    }
    previous_path = storage.DB_PATH
    try:
        with TemporaryDirectory(prefix='prism-analysis-latency-') as folder:
            storage.DB_PATH = Path(folder) / 'catalog.sqlite3'
            for rows, width in zip(args.rows, args.features):
                random = np.random.default_rng(42)
                values = random.normal(size=(rows, width))
                sparse = int(width * .9)
                values[:, :sparse][random.random(size=(rows, sparse)) < .75] = np.nan
                frame = pd.DataFrame(values, columns=[f'feature_{index:03}' for index in range(width)])
                frame['target'] = random.normal(size=rows)
                started = time.perf_counter()
                dataset = storage.save(f'benchmark {rows}x{width}', frame)
                registration_ms = round((time.perf_counter() - started) * 1000, 3)
                del frame, values
                identifier = dataset['id']
                config = AnalysisConfig(method='ridge', target='target')
                previous_candidates.recommend(identifier, config)
                feature_candidates.recommend(identifier, config)
                (before, first), (after, second) = compare(
                    lambda: previous_candidates.recommend(identifier, config),
                    lambda: feature_candidates.recommend(identifier, config), args.repetitions, clear)
                assert first == second
                descriptive = AnalysisConfig(method='descriptive', features=[column['name'] for column in dataset['columns']])
                (before_check, first), (after_check, second) = compare(
                    lambda: previous_preflight.check(identifier, descriptive),
                    lambda: preflight.check(identifier, descriptive), args.repetitions, clear)
                assert first == second
                report['fixtures'].append({
                    'rows': rows, 'numeric_features': width, 'total_columns': width + 1,
                    'registration_ms': registration_ms,
                    'recommendation': {'baseline': before, 'current': after, 'identical_output': True},
                    'descriptive_preflight': {'baseline': before_check, 'current': after_check, 'identical_output': True},
                })
            source = engine.source(identifier)
            aggregates = ','.join(f'sum({engine.finite(column["name"])}) AS n{i}' for i, column in enumerate(dataset['columns']))
            query = f'SELECT {aggregates} FROM ({source}) AS source'

            def concurrent(module):
                barrier = Barrier(2)  # The default engine has two execution slots.

                def scan(_):
                    with engine.session() as connection:
                        barrier.wait(timeout=30)
                        return module.scan(connection, query)

                with ThreadPoolExecutor(max_workers=2) as pool:
                    return list(pool.map(scan, range(2)))

            (before, first), (after, second) = compare(
                lambda: concurrent(previous_preflight), lambda: concurrent(preflight), args.repetitions, clear)
            assert first == second
            report['concurrent_preflight'] = {'baseline': before, 'current': after, 'identical_output': True}
            if not args.skip_relationships:
                report['relationships'] = relationships(commit, args.repetitions, clear)
    finally:
        storage.DB_PATH = previous_path
        clear()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, help='Baseline Git commit/ref containing the compared modules.')
    parser.add_argument('--output', type=Path, help='Optional JSON destination; existing paths are never overwritten.')
    parser.add_argument('--rows', nargs='+', type=int, default=[30000, 150000])
    parser.add_argument('--features', nargs='+', type=int, default=[300, 64])
    parser.add_argument('--repetitions', type=int, default=5)
    parser.add_argument('--skip-relationships', action='store_true')
    args = parser.parse_args()
    if len(args.rows) != len(args.features) or not args.rows or min(*args.rows, *args.features, args.repetitions) < 1:
        parser.error('Supply equally sized positive --rows/--features lists and positive --repetitions.')
    if args.output and (args.output.exists() or args.output.is_symlink()):
        parser.error('--output already exists; choose a new destination.')
    commit = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', f'{args.base}^{{commit}}'], cwd=REPOSITORY, text=True).strip()
    # Imports must follow thread configuration and use only this fresh catalog.
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'POLARS_MAX_THREADS'):
        os.environ.setdefault(key, '2')
    os.environ['DATA_VIZ_MODE'] = 'local'
    os.environ['DATA_VIZ_EXECUTION_ENGINE'] = 'polars'
    sys.path.insert(0, str(REPOSITORY / 'backend'))
    report = run(args, commit)
    encoded = json.dumps(report, indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            output.write(encoded)
    print(encoded, end='')


if __name__ == '__main__':
    main()
