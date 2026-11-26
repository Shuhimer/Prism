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
