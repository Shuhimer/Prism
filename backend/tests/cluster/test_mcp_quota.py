"""Exercise the shared quota through both authenticated API replicas."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from app.cluster import db

LIST = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'}
# Missing analysis arguments exercise dispatch without creating a job.
SUBMIT = {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'run_analysis'}}


def test_mcp_quota_is_atomic_and_isolated_across_replicas(cluster):
    workspace = 'mcp-quota-' + uuid4().hex
    with cluster['client'](workspace) as first, cluster['client'](workspace, port=18081) as second:
        for client in (first, second):
            assert client.get('/api/me').status_code == 200
        with db.connection() as conn:
            seconds = conn.execute("SELECT extract(epoch FROM clock_timestamp()) AS seconds").fetchone()['seconds']
        remaining = 60 - float(seconds % 60)
        if remaining < 10:
            time.sleep(remaining + 0.1)

        barrier = Barrier(8)

        def submit(index):
            client = (first, second)[index % 2]
            barrier.wait(timeout=5)
            return client.post('/api/mcp', json=SUBMIT)

        with ThreadPoolExecutor(max_workers=8) as executor:
            responses = list(executor.map(submit, range(8)))
        assert sorted(response.status_code for response in responses) == [200] + [429] * 7
        for response in responses:
            if response.status_code == 429:
                assert 1 <= int(response.headers['Retry-After']) <= 60
            else:
                assert response.json()['result']['isError']

        for client in (first, second, first):
            assert client.post('/api/mcp', json=LIST).status_code == 200
        assert second.post('/api/mcp', json=LIST).status_code == 429

        with cluster['client'](workspace) as different_subject:
            different_subject.headers['Authorization'] = 'Bearer ' + cluster['token'](workspace, subject='another-user')
            assert different_subject.post('/api/mcp', json=SUBMIT).status_code == 200
        with cluster['client'](workspace + '-other') as different_workspace:
            assert different_workspace.post('/api/mcp', json=SUBMIT).status_code == 200

        with db.connection() as conn:
            conn.execute(
                'UPDATE prism_mcp_quota SET expires_at = expires_at - 60 WHERE workspace = %s AND subject = %s',
                (workspace, 'user'),
            )
        assert second.post('/api/mcp', json=SUBMIT).status_code == 200
        assert first.post('/api/mcp', json=SUBMIT).status_code == 429
