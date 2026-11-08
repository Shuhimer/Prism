#!/usr/bin/env python3
"""Portable observed-cost benchmark; never a 100M-row certification or SLA.

Run with .venv/bin/python tools/benchmark_chart_analysis_expansion.py --rows 1000000.
Source generation uses Polars lazy sink_parquet; service calls receive dataset IDs.
Each measured case has a fresh process and temporary catalog. RSS includes Python,
imports and dataset registration; the incremental high-water mark is also reported.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))


def rss_bytes():
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('VmRSS:'):
            return int(line.split()[1]) * 1024
    return None


def worker(args):
    from app import storage, sql_charts, sql_analysis
    from app.charts import ChartConfig
    from app.analysis import AnalysisConfig
    with tempfile.TemporaryDirectory(prefix='expansion-case-') as temporary:
        folder = Path(temporary)
        storage.DB_PATH = folder / 'catalog.sqlite'
        shutil.copyfile(args.source, folder / 'input.parquet')
        registered = storage.register('Portable generated benchmark', {'kind': 'file', 'path': 'input.parquet'})
        baseline_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        baseline_current = rss_bytes()
        observed = {'sampled_rss_peak_bytes': baseline_current or 0, 'temp_spill_peak_bytes': 0, 'samples': 0}
        stop = threading.Event()

        def monitor():
            while not stop.is_set():
                observed['samples'] += 1
                observed['sampled_rss_peak_bytes'] = max(observed['sampled_rss_peak_bytes'], rss_bytes() or 0)
                size = 0
                for path in (folder / 'query-tmp').rglob('*'):
                    try:
                        if path.is_file():
                            size += path.stat().st_size
                    except FileNotFoundError:
                        pass
                observed['temp_spill_peak_bytes'] = max(observed['temp_spill_peak_bytes'], size)
                stop.wait(.005)

        monitor_thread = threading.Thread(target=monitor, daemon=True)
        monitor_thread.start()
        started = time.perf_counter()
        try:
            if args.case == 'ecdf':
                result = sql_charts.prepare(registered['id'], ChartConfig(kind='ecdf', y='value', group='g', bins=60))
                assert result['distribution']['mode'] == 'binned'
                assert result['distribution']['valid_rows'] == args.rows
                assert sum(row['count'] for row in result['data']) == args.rows
                summary = {'mode': 'binned', 'valid_rows': result['distribution']['valid_rows'],
                           'count_total': sum(row['count'] for row in result['data']),
                           'output_points': len(result['data']), 'approximate': result['distribution']['approximate'],
                           'entrypoint': 'app.sql_charts.prepare'}
            else:
                result = sql_analysis.run(registered['id'], AnalysisConfig(method='chi_square', features=['g', 'h']))
                assert result['used_rows'] == args.rows and not result['sampled']
                assert result['automatic_selection']['selected_rows'] == args.rows
                observed_cells = next(table['rows'] for table in result['tables'] if table['title']=='Observed counts')
                assert sum(cell['value'] for cell in observed_cells)==args.rows
                summary = {'valid_rows': result['used_rows'], 'sampled': result['sampled'],
                           'contingency_cells':len(observed_cells), 'observed_count_total':sum(cell['value'] for cell in observed_cells),
                           'selection': result['automatic_selection'],
                           'output_table_rows': sum(len(table['rows']) for table in result['tables']),
                           'entrypoint': 'app.sql_analysis.run'}
            elapsed = time.perf_counter() - started
        finally:
            stop.set()
            monitor_thread.join()
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        summary.update(source_rows=result['source_rows'], elapsed_seconds=elapsed,
                       max_rss_absolute_bytes=peak, baseline_max_rss_bytes=baseline_peak,
                       baseline_current_rss_bytes=baseline_current,
                       max_rss_high_water_delta_bytes=max(0, peak-baseline_peak),
                       output_json_bytes=len(json.dumps(result, ensure_ascii=False, allow_nan=False).encode()),
                       spill_observed=observed['temp_spill_peak_bytes'] > 0, **observed)
        print(json.dumps(summary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=1_000_000)
    parser.add_argument('--output', default='docs/validation/evidence/chart-analysis-expansion/c01/test-results/compute-benchmark.json')
    parser.add_argument('--case', choices=['ecdf', 'chi_square'])
    parser.add_argument('--source')
    args = parser.parse_args()
    if args.rows <= 5000:
        parser.error('--rows must exceed 5000 to exercise high-distinct approximation')
    if args.case:
        worker(args)
        return
    import polars as pl
    with tempfile.TemporaryDirectory(prefix='expansion-portable-') as temporary:
        source = Path(temporary) / 'generated.parquet'
        started = time.perf_counter()
        frame = pl.LazyFrame().select(pl.int_range(0, args.rows).alias('i')).select(
            pl.col('i').cast(pl.Float64).alias('value'),
            (pl.col('i') % 4).cast(pl.String).alias('g'),
            ((pl.col('i') // 3) % 5).cast(pl.String).alias('h'))
        frame.sink_parquet(source)
        report = {'schema_version': 1, 'rows_actually_executed': args.rows,
                  'generated_parquet_bytes': source.stat().st_size,
                  'generation_seconds': time.perf_counter()-started,
                  'generation': 'Polars lazy int_range/select/sink_parquet; no raw pandas collection',
                  'query_memory_setting': os.environ.get('DATA_VIZ_QUERY_MEMORY', '256MB'),
                  'query_threads_setting': os.environ.get('DATA_VIZ_QUERY_THREADS', '2'),
                  'python_version': sys.version.split()[0], 'polars_version': pl.__version__,
                  'notes': ['Observed elapsed time is not an SLA; this run does not validate 100,000,000 rows.',
                            'Absolute max RSS includes interpreter/imports/registration. Delta is growth of the process high-water mark after registration, not total query allocation.',
                            'Spill observation polls service query-tmp files every 5ms; zero observed bytes does not rule out transient spill.',
                            'Fresh subprocess per case; dataset registration/profiling and source generation are outside measured service elapsed time.'],
                  'cases': {}}
        for case in ['ecdf', 'chi_square']:
            command = [sys.executable, str(Path(__file__).resolve()), '--case', case,
                       '--source', str(source), '--rows', str(args.rows)]
            finished = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
            if finished.returncode:
                raise RuntimeError(f'{case} worker failed: {finished.stderr[-6000:]}')
            report['cases'][case] = json.loads(finished.stdout)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
