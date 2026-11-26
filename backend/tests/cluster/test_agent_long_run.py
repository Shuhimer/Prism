"""Drive a durable agent through real queue workers and two API replicas."""
import time
from uuid import uuid4

from ..ai.test_agent_http_integration import completion, fake_provider


def test_long_task_finishes_on_remote_workers_after_client_disconnect(cluster, fake_provider):
    from app.cluster import db

    provider = fake_provider()
    workspace = 'long-run-' + uuid4().hex
    with cluster['client'](workspace) as author:
        model = author.post('/api/ai-models', json={
            'name': 'Long task fixture', 'model': 'fixture', 'text_only': True,
            'base_url': provider.url,
        })
        assert model.status_code == 201, model.text
        for step in range(14):
            provider.replies.append(completion(calls=[
                (f'a-{step}', 'workspace_metadata', {}), (f'b-{step}', 'workspace_metadata', {}),
            ]))
        provider.replies.append(completion('Long task complete'))
        started = author.post('/api/agent/runs', json={'request_id': uuid4().hex,
            'request': {'message': 'Review the workspace', 'context': {'page': 'data'},
                        'model_id': model.json()['id']}})
        assert started.status_code == 200, started.text
        identifier = started.json()['id']

    # No run GET requests while the dispatcher/worker advances through phases.
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        with db.connection() as conn:
            state = conn.execute('SELECT state FROM prism_agent_runs WHERE id=%s', (identifier,)).fetchone()['state']
        if state in {'completed', 'paused', 'ready'}:
            break
        time.sleep(.25)
    with cluster['client'](workspace, 18081) as other_replica:
        restored = other_replica.get('/api/agent/runs/' + identifier)
        assert restored.status_code == 200, restored.text
        run = restored.json()
    assert run['state'] == 'completed', (run['state'], run['error'])
    assert run['phase'] > 0 and run['calls'] == 15
    assert run['reply']['message'] == 'Long task complete'


def test_browser_heartbeat_and_expiry_across_api_replicas(cluster):
    """Only the creating tab can renew a waiting task, even across dispatchers."""
    from datetime import datetime, timedelta, timezone
    from app.cluster import db

    workspace = 'browser-lease-' + uuid4().hex
    identifier, session = uuid4().hex, str(uuid4())
    stamp = datetime.now(timezone.utc)
    expiry = (stamp + timedelta(seconds=30)).isoformat()
    path = '/api/agent/runs/' + identifier
    heartbeat = '/api/agent/runs/browser-heartbeat'
    with cluster['client'](workspace) as first, cluster['client'](workspace, 18081) as second:
        assert first.get('/api/me').status_code == 200
        with db.connection() as conn:
            conn.execute("""INSERT INTO prism_agent_runs
                (id,workspace,owner,request,reply,state,phase,revision,calls,tokens,created_at,updated_at)
                VALUES(%s,%s,'user','{}','{}','waiting_user',1,1,0,0,%s,%s)""",
                (identifier, workspace, stamp.isoformat(), stamp.isoformat()))
            conn.execute('INSERT INTO prism_agent_browser_leases VALUES(%s,%s,%s,%s,%s)',
                         (identifier, workspace, 'user', session, expiry))

        def deadline():
            with db.connection() as conn:
                return conn.execute('SELECT expires_at FROM prism_agent_browser_leases WHERE run_id=%s',
                                    (identifier,)).fetchone()['expires_at']

        assert first.post(heartbeat, json={'browser_session': str(uuid4())}).status_code == 204
        assert deadline() == expiry
        assert second.post(heartbeat, json={'browser_session': session}).status_code == 204
        assert deadline() > expiry
        with db.connection() as conn:
            conn.execute('UPDATE prism_agent_browser_leases SET expires_at=%s WHERE run_id=%s',
                         ((stamp - timedelta(seconds=1)).isoformat(), identifier))
        # The dispatcher must perform cancellation without the browser polling.
        end = time.monotonic() + 12
        while time.monotonic() < end:
            with db.connection() as conn:
                state = conn.execute('SELECT state FROM prism_agent_runs WHERE id=%s', (identifier,)).fetchone()['state']
            if state == 'cancelled':
                break
            time.sleep(.1)
        assert state == 'cancelled'
        assert second.post(heartbeat, json={'browser_session': session}).status_code == 204
        assert first.get(path).json()['state'] == 'cancelled'
