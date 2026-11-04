"""Evidence-driven multi-step execution and public progress privacy."""
import json
import threading
import time
from ..support.agent import dataset, configured
from ..support.agent import tool, request
from app import agent, jobs
from app.features import agent_progress


def test_plan_evidence_recovery_and_no_private_reasoning(dataset, configured, monkeypatch):
    responses = iter([
        {'reasoning_content': 'PRIVATE_REASONING', 'tool_calls': [tool('plan_task', {'steps': ['Inspect columns', 'Compare groups']})]},
        {'tool_calls': [tool('dataset_metadata', {'dataset_id': dataset, 'columns': ['missing']})]},
        {'tool_calls': [tool('dataset_metadata', {'dataset_id': dataset, 'columns': ['x']})]},
        {'content': 'Checked the aggregate statistics.'},
    ])
    contexts = []
    def provider(messages, schemas, deadline):
        contexts.append(json.dumps(messages))
        return next(responses)
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat(request(dataset))
    assert 'PRIVATE_REASONING' not in json.dumps(reply)
    assert 'secret-key' not in json.dumps(reply)
    assert any(e['phase'] == 'plan' and e['steps'][0] == 'Inspect columns' for e in reply['progress'])
    assert any(e['phase'] == 'rejected' for e in reply['progress'])
    assert any('1 columns; 4 filtered rows' in e['summary'] for e in reply['progress'])
    outputs = [json.loads(m['content']) for m in json.loads(contexts[-1]) if m['role'] == 'tool']
    assert outputs[-1]['columns'][0]['mean'] == 2.0
    assert 'recovery' in contexts[-1]


def test_running_job_exposes_progress_before_completion(dataset, configured, monkeypatch):
    ready, release = threading.Event(), threading.Event()
    count = 0
    def provider(messages, schemas, deadline):
        nonlocal count
        count += 1
        if count == 1:
            return {'tool_calls': [tool('plan_task', {'steps': ['Inspect metadata']})]}
        ready.set()
        assert release.wait(5)
        return {'content': 'Done'}
    monkeypatch.setattr(agent, 'provider', provider)
    job = jobs.submit('agent_chat', agent.chat, request(dataset))
    try:
        assert ready.wait(5)
        live = jobs.get(job['id'])
        assert live['status'] == 'running'
        assert any(e['phase'] == 'plan' for e in live['result']['progress'])
    finally:
        release.set()
    for _ in range(100):
        final = jobs.get(job['id'])
        if final['status'] == 'succeeded': break
        time.sleep(.02)
    assert final['result']['value']['progress'][-1]['phase'] == 'complete'


def test_public_plan_bounds():
    import pytest
    from pydantic import ValidationError
    for steps in [[], ['x'] * 7, ['x' * 161]]:
        with pytest.raises(ValidationError): agent.PublicPlan(steps=steps)


def test_cluster_progress_requires_current_lease(monkeypatch):
    from contextlib import contextmanager
    from app.cluster import db, repository
    from app.cluster.context import scope, Attempt
    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    queries = []
    class Connection:
        def execute(self, *args): queries.append(args)
    @contextmanager
    def connection(): yield Connection()
    monkeypatch.setattr(db, 'connection', connection)
    monkeypatch.setattr(repository, 'guard', lambda conn: (_ for _ in ()).throw(repository.LostLease('Expired')))
    import pytest
    with scope('user', 'workspace', Attempt('job', 1, 'result')):
        with pytest.raises(repository.LostLease): agent_progress.Progress().add('model', 'Next action')
    assert not queries
