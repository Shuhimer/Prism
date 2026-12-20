"""Bounded functional concurrency samples for release acceptance."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import statistics
from threading import Barrier
import time
from uuid import uuid4

import pytest


MIXED_LOAD_USERS = (1, 4, 16)
MIXED_LOAD_WORKSPACES = 3
MIXED_LOAD_ROWS = 120


def await_job(client,response,timeout=45):
    assert response.status_code==202,response.text
    job=response.json();deadline=time.monotonic()+timeout
    while job['status'] not in {'succeeded','failed','cancelled'}:
        assert time.monotonic()<deadline,'load sample job timeout'
        time.sleep(.1)
        response=client.get('/api/jobs/'+job['id']);assert response.status_code==200,response.text
        job=response.json()
    assert job['status']=='succeeded',job.get('error')
    return job


def p95(ordered):
    return ordered[math.ceil(len(ordered) * 0.95) - 1]


def summary(samples):
    ordered=sorted(item['seconds'] for item in samples)
    return {'requests':len(samples),'successes':sum(item['success'] for item in samples),
            'success_rate':sum(item['success'] for item in samples)/len(samples),
            'p50_seconds':statistics.median(ordered),
            'p95_seconds':p95(ordered),
            'max_seconds':max(ordered),
            'unique_jobs':len({item['job_id'] for item in samples if item['job_id']}),
            'errors':[item['error'] for item in samples if not item['success']]}


def test_release_concurrency_sample(cluster):
    datasets=[]
    content=('group,value\n'+''.join(f'g{i%10},{i}\n' for i in range(1000))).encode()
    for index in range(3):
        workspace='release-load-'+uuid4().hex
        with cluster['client'](workspace) as client:
            job=await_job(client,client.post('/api/datasets',files={'file':('load.csv',content)}))
            datasets.append((workspace,job['result']['dataset_id']))
    requests=[datasets[i%len(datasets)] for i in range(36)]
    def query(source):
        start=time.monotonic();job=None
        try:
            with cluster['client'](source[0]) as client:
                job=await_job(client,client.post('/api/datasets/'+source[1]+'/chart',json={'kind':'bar','x':'group','y':'value','aggregation':'sum'}))
                rows=job['result']['value']['data']
                assert sum(row['value'] for row in rows)==499500
            return {'seconds':time.monotonic()-start,'success':True,'job_id':job['id'],'error':None}
        except Exception as exc:
            return {'seconds':time.monotonic()-start,'success':False,'job_id':job['id'] if job else None,'error':str(exc)}
    with ThreadPoolExecutor(max_workers=12) as pool: cold=list(pool.map(query,requests))
    with ThreadPoolExecutor(max_workers=12) as pool: warm=list(pool.map(query,requests))
    report={'scope':'local functional concurrency sample; not production capacity or SLA',
            'workspaces':3,'rows_per_dataset':1000,'concurrency':12,'requests_per_phase':36,
            'poll_interval_seconds':.1,'cold':summary(cold),'warm':summary(warm)}
    report['warm_reused_cold_jobs']={item['job_id'] for item in warm if item['success']}<={item['job_id'] for item in cold if item['success']}
    destination=Path(os.environ.get('PRISM_LOAD_REPORT',str(Path(__file__).resolve().parents[3]/'.cluster-local/release-load.json')))
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(report,ensure_ascii=False))
    assert report['cold']['success_rate']==1,report
    assert report['warm']['success_rate']==1,report
    assert report['cold']['unique_jobs']==3,report
    assert report['warm_reused_cold_jobs'],report


@pytest.mark.skipif(os.environ.get('PRISM_RUN_MIXED_LOAD_TESTS') != '1',
                    reason='Set PRISM_RUN_MIXED_LOAD_TESTS=1 for the mixed release sample')
def test_release_mixed_user_concurrency(cluster):
    try:
        rounds = int(os.environ.get('PRISM_MIXED_LOAD_ROUNDS', '3'))
    except ValueError:
        pytest.fail('PRISM_MIXED_LOAD_ROUNDS must be a positive integer')
    if rounds < 1:
        pytest.fail('PRISM_MIXED_LOAD_ROUNDS must be a positive integer')

    completed = []
    try:
        for _ in range(rounds):
            completed.append(run_mixed_load_round(cluster))
    finally:
        report = summarize_mixed_load(completed, rounds)
        if destination := os.environ.get('PRISM_MIXED_LOAD_REPORT'):
            path = Path(destination)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report))


def summarize_mixed_load(completed, rounds):
    waves = []
    for users in MIXED_LOAD_USERS:
        samples = [sample for batch in completed for sample in batch[users]]
        if not samples:
            continue
        durations = {
            name: [sample['durations'][name] for sample in samples]
            for name in samples[0]['durations']
        }
        user_flows = summary(samples)
        del user_flows['errors']
        waves.append({
            'concurrent_users': users,
            'user_flows': user_flows,
            'operation_sample_counts': {name: len(values) for name, values in durations.items()},
            'operation_p95_seconds': {name: p95(sorted(values)) for name, values in durations.items()},
        })

    verified = True if len(completed) == rounds else None
    return {
        'schema_version': 1,
        'scope': 'authenticated functional load sample',
        'workspaces': MIXED_LOAD_WORKSPACES,
        'rows_per_dataset': MIXED_LOAD_ROWS,
        'rounds': rounds,
        'rounds_completed': len(completed),
        'waves': waves,
        'queue_drained': verified,
        'cancelled_lease_released': verified,
        'worker_supervisors_running': verified,
    }


def run_mixed_load_round(cluster):
    from app.cluster import db, repository

    row_count = MIXED_LOAD_ROWS
    subjects = [f'load-user-{index}' for index in range(max(MIXED_LOAD_USERS))]
    fields = ('reading', 'reference')
    preview = {'charts': [{'kind': 'scatter', 'x': 'row_id', 'y': field} for field in fields]}
    analysis = {'method': 'descriptive', 'features': list(fields)}
    sources = []
    assigned = [index % MIXED_LOAD_WORKSPACES for index in range(len(subjects))]

    def checked(response, status=200):
        assert response.status_code == status, response.text
        return response.json()

    def submit(client, route, body):
        job = await_job(client, client.post(route, json=body), timeout=120)
        assert job['attempt'] == 1, (route, job['attempt'])
        return job

    for index in range(MIXED_LOAD_WORKSPACES):
        workspace = 'mixed-load-' + uuid4().hex
        rows = [
            {'row_id': number, 'region': 'east' if number % 2 else 'west',
             'reading': index * 1000 + number, 'reference': index * 2000 + 3 * number}
            for number in range(1, row_count + 1)
        ]
        csv = 'row_id,region,reading,reference\n' + ''.join(
            f"{row['row_id']},{row['region']},{row['reading']},{row['reference']}\n" for row in rows
        )
        with cluster['client'](workspace) as owner:
            uploaded = owner.post('/api/datasets', files={'file': ('measurements.csv', csv, 'text/csv')})
            dataset = await_job(owner, uploaded)['result']['dataset_id']
            route = '/api/datasets/' + dataset
            board = '/api/dashboards/' + uuid4().hex
            widget = {'id': 'filtered-chart', 'kind': 'chart', 'datasetId': dataset,
                      'config': {'title': 'East readings', 'kind': 'bar', 'x': 'region', 'y': 'reading',
                                 'aggregation': 'sum', 'cross_filters': [
                                     {'column': 'region', 'operator': 'in', 'values': ['east']},
                                 ]}}
            checked(owner.put(board, json={'name': 'Readings', 'widgets': [widget]}))
            for user, home in zip(subjects, assigned, strict=True):
                if home == index:
                    checked(owner.put(board + '/members', json={'subject': user, 'role': 'viewer'}))
            sources.append({'workspace': workspace, 'route': route, 'board': board, 'rows': rows,
                            'dashboard_chart': widget['config']})

    def flow(client, source, rotation):
        route, board, rows = source['route'], source['board'], source['rows']

        def grid():
            pages = []
            columns = list(rows[0])
            for offset in (0, row_count - 12):
                job = submit(client, route + '/query', {'columns': columns, 'offset': offset, 'limit': 12,
                                                         'sort': {'column': 'row_id', 'direction': 'asc'}})
                page = job['result']['value']
                assert page['rows'] == rows[offset:offset + 12]
                assert page['total_rows'] == row_count
                assert page['has_more'] == (offset + 12 < row_count)
                pages.append(page['rows'])
            return pages

        def charts():
            job = submit(client, route + '/chart-previews', preview)
            values = job['result']['value']['results']
            points = []
            for field, item in zip(fields, values, strict=True):
                chart = item['value']
                assert chart['source_rows'] == row_count and chart['truncated'] is False
                actual = sorted((row['x'], row['y']) for row in chart['data'])
                assert actual == [(row['row_id'], row[field]) for row in rows]
                points.append(actual)
            return points

        def dashboard_filter():
            dashboard = checked(client.get(board))
            config = dashboard['widgets'][0]['config']
            job = submit(client, route + '/chart', config)
            filtered = job['result']['value']
            east = [row['reading'] for row in rows if row['region'] == 'east']
            actual = [(row['label'], row['value']) for row in filtered['data']]
            assert filtered['source_rows'] == len(east) and filtered['truncated'] is False
            assert actual == [('east', sum(east))]
            return actual, job['id']

        def statistics():
            job = submit(client, route + '/analysis', analysis)
            values = {row['column']: (row['count'], row['mean'])
                      for row in job['result']['analysis']['tables'][0]['rows']}
            assert values == {field: (row_count, sum(row[field] for row in rows) / row_count)
                              for field in fields}
            return values

        operations = [grid, charts, dashboard_filter, statistics]
        results, durations = {}, {}
        for operation in operations[rotation:] + operations[:rotation]:
            start = time.monotonic()
            results[operation.__name__] = operation()
            durations[operation.__name__] = time.monotonic() - start
        filtered, chart_job = results['dashboard_filter']
        results['dashboard_filter'] = filtered
        return results, chart_job, durations

    baseline = []
    for source in sources:
        with cluster['client'](source['workspace']) as owner:
            baseline.append(flow(owner, source, 0))

    waves = {}
    for users in MIXED_LOAD_USERS:
        barrier = Barrier(users)

        def request(index):
            home = assigned[index]
            source = sources[home]
            foreign_index = (home + 1) % len(sources)
            foreign = sources[foreign_index]
            subject = subjects[index]
            with cluster['client'](source['workspace'], 18080 + index % 2) as client:
                client.headers['Authorization'] = 'Bearer ' + cluster['token'](source['workspace'], subject)
                barrier.wait(timeout=30)
                start = time.monotonic()
                assert checked(client.get('/api/me'))['subject'] == subject
                actual, job, durations = flow(client, source, index % 4)
                assert actual == baseline[home][0]
                assert checked(client.get(source['board']))['role'] == 'viewer'
                assert client.put(source['board'], json={'name': 'Unauthorized edit', 'revision': 1}).status_code == 403
                assert client.get(foreign['board']).status_code in {403, 404}
                assert client.post(foreign['route'] + '/chart', json=foreign['dashboard_chart']).status_code in {403, 404}
                assert client.get('/api/jobs/' + baseline[foreign_index][1]).status_code in {403, 404}
            return {'seconds': time.monotonic() - start, 'success': True, 'job_id': job, 'error': None,
                    'durations': durations}

        with ThreadPoolExecutor(max_workers=users) as pool:
            waves[users] = list(pool.map(request, range(users)))

    source = sources[0]
    with cluster['client'](source['workspace']) as owner, cluster['client'](source['workspace'], 18081) as member:
        member.headers['Authorization'] = 'Bearer ' + cluster['token'](source['workspace'], subjects[0])
        # Block outbox allocation until the test has claimed a real batch lease.
        # The API and the claim use separate committed database transactions.
        with db.pool().connection() as gate:
            gate.execute('SELECT pg_advisory_xact_lock(74213179)')
            job = checked(owner.post(source['route'] + '/analysis', json=analysis), status=202)
            claimed = repository.claim(job['id'])
            assert claimed['status'] == 'running'
            cancel = '/api/jobs/' + job['id'] + '/cancel'
            assert member.post(cancel).status_code == 403
            assert checked(owner.post(cancel))['status'] == 'cancelled'
            assert not repository.heartbeat(job['id'], claimed['attempt'])
        submit(owner, source['route'] + '/analysis', analysis)

    for index, source in enumerate(sources):
        with cluster['client'](source['workspace'], 18080 + index % 2) as owner:
            board = checked(owner.get(source['board']))
            assert (board['revision'], board['name']) == (1, 'Readings')
            deadline = time.monotonic() + 30
            while True:
                operations = checked(owner.get('/api/operations'))
                if not (operations['jobs'].get('queued') or operations['jobs'].get('running')
                        or operations['pending_outbox']):
                    break
                assert time.monotonic() < deadline, operations
                time.sleep(.1)
            assert operations['expired_leases'] == operations['failed_last_hour'] == 0
            checked(owner.get('/api/ready'))
    assert all(process.poll() is None for process in cluster['workers'])

    return waves
