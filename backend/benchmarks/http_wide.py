"""Disposable localhost HTTP baseline; real API, wide Parquet and concurrent clients.

Not a browser/GPU, authenticated tenant, broker/S3 or Kubernetes benchmark.
Run with the backend Python environment. The server/data are always removed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import time

import httpx
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]


def percentiles(values):
    if not values:
        return None
    return {name: round(float(np.percentile(values, q)), 3) for name, q in [('p50', 50), ('p95', 95), ('max', 100)]}


def generate(path, count, width):
    rng = np.random.default_rng(20261106)
    ids = np.arange(count, dtype=np.int64)
    # Ten percent of numeric columns have no missing values; others have ~20% nulls.
    arrays = {'id': pa.array(ids), 'group': pa.array([f'G{i%10}' for i in ids]),
              'external_key': pa.array([f'{i:08x}-{rng.bytes(12).hex()}' for i in ids])}
    expected = {}
    complete = max(1, (width - 3) // 10)
    for col in range(width - 3):
        values = rng.normal(col, 10, count)
        missing = np.zeros(count, dtype=bool) if col < complete else rng.random(count) < .2
        name = f'm{col:03d}'
        arrays[name] = pa.array(values, mask=missing)
        expected[name] = {'count': int((~missing).sum()), 'mean': float(values[~missing].mean())}
        if col == 0:
            expected['groups'] = {f'G{i}': float(values[ids % 10 == i].sum()) for i in range(10)}
    pq.write_table(pa.table(arrays), path, compression='zstd', row_group_size=10000)
    return expected


class Monitor:
    def __init__(self, pid):
        self.pid, self.peak = pid, 0
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.sample, daemon=True)

    def sample(self):
        while not self.stop.wait(.02):
            try:
                pages = int(Path(f'/proc/{self.pid}/statm').read_text().split()[1])
                self.peak = max(self.peak, pages * os.sysconf('SC_PAGE_SIZE'))
            except (FileNotFoundError, ProcessLookupError):
                return

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()


def wait_ready(client, process):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError('Disposable API failed to start; see server_log_tail in report.')
        try:
            if client.get('/api/ready').status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(.1)
    raise TimeoutError('Disposable API readiness timeout')


def run_wave(base, dataset, users, rounds, features, expected, rows):
    barrier = threading.Barrier(users)
    def user_flow(user):
        output = []
        with httpx.Client(base_url=base, timeout=120, trust_env=False) as client:
            barrier.wait(timeout=30)
            for iteration in range(rounds):
                offset = (user * 113 + iteration * 7) % (rows - 20)
                requests = [
                    ('chart', '/chart', {'kind':'bar','x':'group','y':'m000','aggregation':'sum'}),
                    ('table', '/query', {'columns':['id','group','m000'],'limit':20,'offset':offset,'sort':{'column':'id','direction':'asc'}}),
                    ('analysis', '/analysis?background=true', {'method':'descriptive','features':features}),
                ]
                for kind, route, payload in requests:
                    started = time.perf_counter()
                    statuses, attempts, response_bytes = [], 0, 0
                    while True:
                        response = client.post('/api/datasets/' + dataset + route, json=payload)
                        statuses.append(response.status_code)
                        response_bytes += len(response.content)
                        # Retry only explicit rejection before job admission, never ambiguous transport failures.
                        retryable = response.status_code == 429 or (response.status_code == 503 and response.headers.get('X-Prism-Error-Code') == 'queue_capacity')
                        if not retryable or attempts >= 4:
                            break
                        attempts += 1
                        retry_after = response.headers.get('Retry-After')
                        retry_seconds = float(retry_after) if retry_after else 2 ** (attempts-1)
                        time.sleep(min(10, max(.5, retry_seconds)))
                    if response.is_error:
                        raise RuntimeError(f'{kind} request rejected: statuses={statuses}, code={response.headers.get("X-Prism-Error-Code")}, retries={attempts}, detail={response.text[:200]}')
                    result = response.json()
                    job_id, job_timing = None, {}
                    if response.status_code == 202:
                        job_id = result['id']
                        deadline = time.monotonic() + 120
                        while result['status'] not in ('succeeded', 'failed', 'cancelled'):
                            if time.monotonic() > deadline:
                                raise TimeoutError('Analysis job timeout')
                            time.sleep(.025)
                            polled = client.get('/api/jobs/' + job_id)
                            polled.raise_for_status()
                            response_bytes += len(polled.content)
                            result = polled.json()
                        assert result['status'] == 'succeeded', result
                        job_timing = result['result'].get('measurements', {})
                        result = result['result']['analysis']
                    if kind == 'chart':
                        assert result['source_rows'] == rows
                        actual = {r['label']:r['value'] for r in result['data']}
                        assert actual.keys() == expected['groups'].keys()
                        assert all(math.isclose(actual[k], v, rel_tol=1e-10, abs_tol=1e-8) for k,v in expected['groups'].items())
                    elif kind == 'table':
                        assert [r['id'] for r in result['rows']] == list(range(offset, offset + 20))
                    else:
                        actual = {r['column']:r for r in result['tables'][0]['rows']}
                        assert actual.keys() == set(features)
                        for column in features:
                            assert actual[column]['count'] == expected[column]['count']
                            assert math.isclose(actual[column]['mean'], expected[column]['mean'], rel_tol=1e-10, abs_tol=1e-8)
                    output.append({'user':user,'iteration':iteration,'kind':kind,'elapsed_ms':round((time.perf_counter()-started)*1000,3),
                                   'statuses':statuses,'retries':attempts,'response_body_bytes':response_bytes,'job_id':job_id,
                                   'compute_ms':result.get('measurements',{}).get('compute_ms'), **job_timing})
        return output
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=users) as pool:
        records = [record for batch in pool.map(user_flow, range(users)) for record in batch]
    job_ids = [r['job_id'] for r in records if r['job_id']]
    assert len(job_ids) == len(set(job_ids)), 'A distinct requested analysis unexpectedly shared a job'
    summary = {}
    for kind in ('chart','table','analysis'):
        selected = [r for r in records if r['kind'] == kind]
        summary[kind] = {field:percentiles([r[field] for r in selected if r.get(field) is not None])
                         for field in ('elapsed_ms','compute_ms','worker_queue_ms','worker_execute_ms')}
    return {'users':users,'rounds':rounds,'elapsed_seconds':round(time.perf_counter()-started,3),'operations':len(records),
            'admission_retries':sum(r['retries'] for r in records),'successful_analysis_jobs':len(job_ids),
            'response_body_bytes':sum(r['response_body_bytes'] for r in records),'latency_ms':summary,'records':records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--rows', type=int, default=30000)
    parser.add_argument('--columns', type=int, default=300)
    parser.add_argument('--users', type=int, nargs='+', default=[4,16])
    parser.add_argument('--rounds', type=int, default=2)
    parser.add_argument('--all-measures', action='store_true',
                        help='Run descriptive statistics for all generated numeric measures in each job')
    args = parser.parse_args()
    if args.rows < 100 or args.columns < 6 or args.rounds < 1 or any(n < 1 or n > 64 for n in args.users):
        parser.error('rows >=100, columns >=6, rounds >=1 and users between 1 and 64 required')
    report = {'passed':False,'baseline_kind':'current implementation; no pre-change comparison','timestamp':datetime.now(timezone.utc).isoformat(),
              'rows':args.rows,'columns':args.columns,'all_measures':args.all_measures,'seed':20261106,'python':platform.python_version(),
              'mode':'local HTTP, one API process, two background job threads, localhost, OS cache not cleared',
              'sla_asserted':False,'s3_bytes':None,'retry_policy':'429 or explicitly marked queue_capacity 503 only; max 4 retries, Retry-After respected','limitations':['No browser/GPU rendering','No independent authenticated users/tenant isolation','No RabbitMQ/S3/Kubernetes','No universal performance SLA'],
              'waves':[]}
    try:
        with tempfile.TemporaryDirectory(prefix='prism-http-wide-') as directory:
            root = Path(directory)
            data = root/'wide.parquet'
            expected = generate(data,args.rows,args.columns)
            report['parquet_bytes'] = data.stat().st_size
            with socket.socket() as bound:
                bound.bind(('127.0.0.1',0))
                port = bound.getsockname()[1]
            env = {**os.environ,'PYTHONPATH':str(ROOT/'backend'),'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(root/'catalog'),
                   'DATA_VIZ_EXECUTION_ENGINE':'polars','POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','DATA_VIZ_QUERY_THREADS':'2',
                   'DATA_VIZ_QUERY_MEMORY':'256MB','NO_PROXY':'127.0.0.1,localhost'}
            # This isolated server never inherits external provider or static-server configuration.
            for key in list(env):
                if key.startswith('PRISM_AI_') or key in ('PRISM_STATIC_DIR','PRISM_DEFAULT_WORKSPACE'):
                    env.pop(key)
            report['execution_limits'] = {k:env[k] for k in ('POLARS_MAX_THREADS','OPENBLAS_NUM_THREADS','DATA_VIZ_QUERY_THREADS','DATA_VIZ_QUERY_MEMORY')}
            log_path = root/'server.log'
            with log_path.open('w') as log:
                process = subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
                try:
                    with Monitor(process.pid) as monitor, httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=180,trust_env=False) as client:
                        wait_ready(client,process)
                        started = time.perf_counter()
                        with data.open('rb') as stream:
                            response = client.post('/api/datasets',files={'file':('wide.parquet',stream,'application/octet-stream')})
                        response.raise_for_status()
                        profile = response.json()
                        assert profile['rows'] == args.rows and len(profile['columns']) == args.columns
                        report['http_upload_profile_seconds'] = round(time.perf_counter()-started,3)
                        report['upload_response_body_bytes'] = len(response.content)
                        count = args.columns - 3 if args.all_measures else min(30, args.columns - 3)
                        features = [f'm{i:03d}' for i in range(count)]
                        # Include incomplete later columns, not only the complete leading columns.
                        if not args.all_measures and args.columns > 40:
                            features[-1] = f'm{args.columns-4:03d}'
                        for users in args.users:
                            print(f'Running {users} clients, {args.rounds} rounds',flush=True)
                            report['waves'].append(run_wave(str(client.base_url).rstrip('/'),profile['id'],users,args.rounds,features,expected,args.rows))
                        report['api_sampled_peak_rss_bytes'] = monitor.peak
                        report['passed'] = True
                finally:
                    process.terminate()
                    try: process.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        process.kill();process.wait(timeout=5)
                    if not report['passed']:
                        report['server_log_tail'] = log_path.read_text()[-6000:]
    except BaseException as error:
        report['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        print(f'Report: {args.report}',flush=True)


if __name__ == '__main__':
    main()
