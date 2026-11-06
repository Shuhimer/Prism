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


def test_cancel_local_agent_stops_tools_and_preserves_cancelled_state(dataset, configured, monkeypatch):
    from app.cluster.control import cancel_job
    ready, release, finished = threading.Event(), threading.Event(), threading.Event()
    submitted = []
    def provider(*args):
        ready.set()
        assert release.wait(5)
        return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': {'method': 'descriptive', 'features': ['x']}})]}
    monkeypatch.setattr(agent, 'provider', provider)
    monkeypatch.setattr(agent, 'submit_analysis', lambda args: submitted.append(args))
    def execute():
        try: return agent.chat(request(dataset))
        finally: finished.set()
    job = jobs.submit('agent_chat', execute)
    try:
        assert ready.wait(5)
        assert cancel_job(job['id'])['status'] == 'cancelled'
    finally:
        release.set()
    assert finished.wait(5)
    assert not submitted
    assert jobs.get(job['id'])['status'] == 'cancelled'


def test_builder_analysis_rejects_dropped_chart_filters(dataset, configured, monkeypatch):
    submitted = []
    responses = iter([
        {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': {'method': 'descriptive', 'features': ['x']}})]},
        {'content': 'Filter mismatch corrected.'},
    ])
    monkeypatch.setattr(agent, 'provider', lambda *args: next(responses))
    monkeypatch.setattr(agent, 'submit_analysis', lambda args: submitted.append(args))
    payload = request(dataset)
    payload['context'].update(page='builder', chart={'kind': 'bar', 'x': 'group', 'y': 'x', 'cross_filters': [{'column': 'group', 'operator': 'in', 'values': ['a']}]})
    reply = agent.chat(payload)
    assert not submitted
    assert any(event['phase'] == 'rejected' for event in reply['progress'])


def test_cancel_queued_local_agent_never_starts(dataset, monkeypatch):
    from types import SimpleNamespace
    pending, executed = [], []
    monkeypatch.setattr(jobs, 'EXECUTOR', SimpleNamespace(submit=lambda callback: pending.append(callback)))
    job = jobs.submit('agent_chat', lambda: executed.append(True))
    assert jobs.cancel_agent(job['id'])['status'] == 'cancelled'
    pending.pop()()
    assert not executed
    assert jobs.get(job['id'])['status'] == 'cancelled'


def test_local_worker_cannot_publish_success_over_cancellation(dataset, monkeypatch):
    from types import SimpleNamespace
    pending = []
    monkeypatch.setattr(jobs, 'EXECUTOR', SimpleNamespace(submit=lambda callback: pending.append(callback)))
    def execute():
        jobs.cancel_agent(agent_progress._local_job.get())
        return {'message': 'Provider response arrived after cancellation'}
    job = jobs.submit('agent_chat', execute)
    pending.pop()()
    final = jobs.get(job['id'])
    assert final['status'] == 'cancelled'
    assert final['result'] is None
