"""Actual PostgreSQL run-store concurrency; uses the standard cluster fixture."""
from concurrent.futures import ThreadPoolExecutor
import threading
from uuid import uuid4

import pytest
from fastapi import HTTPException
from app import agent_runs as runs
from app.cluster.context import scope


def prepare(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    monkeypatch.setenv('PRISM_AI_BASE_URL', 'http://localhost/v1')
    monkeypatch.setenv('PRISM_AI_API_KEY', 'run-store-fixture-key')
    monkeypatch.setenv('PRISM_AI_MODEL', 'run-store-fixture-model')
    monkeypatch.setattr(runs, 'advance', lambda *_: None)


def test_pg_run_answers_owner_scope_and_cancel(cluster, monkeypatch):
    prepare(monkeypatch)
    workspace = 'agent-store-' + uuid4().hex
    with scope('owner', workspace):
        first = runs.start(runs.Start(request_id='request', request={'message': 'Report', 'context': {'page': 'builder'}}))
        assert runs.update(first['id'], first['revision'], state='waiting_user', reply={'question': {'id': 'q', 'question': 'Audience?', 'options': ['Management']}})
    barrier = threading.Barrier(2)
    def answer():
        with scope('owner', workspace):
            barrier.wait()
            return runs.answer(first['id'], runs.Answer(question_id='q', answer='Management'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: answer(), range(2)))
    assert all(result['phase'] == 1 for result in results)
    with scope('owner', workspace):
        restored = runs.get(first['id'])
        assert len(restored['request']['user_answers']) == 1
        with pytest.raises(HTTPException) as conflict:
            runs.answer(first['id'], runs.Answer(question_id='q', answer='Other'))
        assert conflict.value.status_code == 409
        old_revision = restored['revision']
        assert runs.cancel(first['id'])['state'] == 'cancelled'
        assert not runs.update(first['id'], old_revision, state='ready')
    for subject, tenant in [('other', workspace), ('owner', workspace + '-other')]:
        with scope(subject, tenant):
            with pytest.raises(HTTPException) as denied:
                runs.get(first['id'])
            assert denied.value.status_code == 404
            assert runs.listing(20)['runs'] == []


def test_pg_run_budget_reservation_serializes_concurrent_calls(cluster, monkeypatch):
    prepare(monkeypatch)
    workspace = 'agent-budget-' + uuid4().hex
    monkeypatch.setattr(runs, 'limits', lambda: {'calls': 5, 'tokens': 1000, 'retention_days': 30})
    with scope('owner', workspace):
        first = runs.start(runs.Start(request_id='request', request={'message': 'Report', 'context': {'page': 'builder'}}))
        # The fixture's dispatcher also scans running runs; a leased running job keeps it from pausing this one.
        from app.cluster import db
        job = uuid4().hex
        with db.connection() as conn:
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,attempt,lease_until) VALUES (%s,%s,'owner','agent_chat','{}','budget','running',1,now()+interval '10 minutes')", (job, workspace))
        assert runs.update(first['id'], first['revision'], state='running', active_job=job)
    def reserve(_):
        with scope('owner', workspace), runs.execution(first['id'], 0):
            try:
                runs.reserve(100)
                runs.reconcile_usage(100, {'total_tokens': 40})
                return True
            except HTTPException as error:
                assert error.status_code == 429
                return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(reserve, range(16)))
    with scope('owner', workspace):
        restored = runs.get(first['id'])
        assert sum(results) == restored['calls'] == 5
        assert restored['tokens'] == 200
        assert runs.update(first['id'], restored['revision'], phase=1)
        with pytest.raises(HTTPException) as stale:
            with runs.execution(first['id'], 0):
                pytest.fail('Late phase must not execute')
        assert stale.value.status_code == 409


def test_pg_stale_parent_cannot_commit_child_or_outbox(cluster, monkeypatch):
    from app import accounts
    from app.cluster import db, repository
    from app.cluster.context import Attempt
    prepare(monkeypatch)
    workspace = 'agent-fence-' + uuid4().hex
    parent = uuid4().hex
    with scope('owner', workspace):
        accounts.ensure_member()
        with db.connection() as conn:
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,attempt,lease_until) VALUES (%s,%s,'owner','agent_chat','{}','parent','running',2,now()+interval '60 seconds')", (parent, workspace))
    payload = {'spec': {'message': 'Report', 'context': {'page': 'builder'}}}
    with scope('owner', workspace, Attempt(parent, 1, 'stale-result')):
        with pytest.raises(repository.LostLease):
            runs.submit_once('agent_chat', payload, 'fenced-child')
    with db.connection() as conn:
        assert conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE workspace=%s AND idempotency_key='fenced-child'", (workspace,)).fetchone()['n'] == 0
        assert conn.execute('SELECT count(*) AS n FROM prism_outbox o JOIN prism_jobs j ON j.id=o.job_id WHERE j.workspace=%s', (workspace,)).fetchone()['n'] == 0
    with scope('owner', workspace, Attempt(parent, 2, 'current-result')):
        first = runs.submit_once('agent_chat', payload, 'fenced-child')
        replay = runs.submit_once('agent_chat', payload, 'fenced-child')
        assert first['id'] == replay['id']
    with db.connection() as conn:
        assert conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE workspace=%s AND idempotency_key='fenced-child'", (workspace,)).fetchone()['n'] == 1
        assert conn.execute('SELECT count(*) AS n FROM prism_outbox WHERE job_id=%s', (first['id'],)).fetchone()['n'] == 1


def test_pg_cancel_before_phase_is_attached_revokes_durable_outbox(cluster, monkeypatch):
    from app.cluster import db, repository
    prepare(monkeypatch)
    workspace = 'agent-cancel-phase-' + uuid4().hex
    with scope('owner', workspace):
        run = runs.start(runs.Start(request_id='request', request={'message': 'Report', 'context': {'page': 'builder'}}))
        assert runs.update(run['id'], run['revision'], state='submitting', tokens=3_000_000_000)
        payload = {'spec': run['request'], '_agent_run': run['id'], '_agent_phase': run['phase']}
        with db.connection() as conn:
            job = runs.submit_once('agent_chat', payload, 'agent-run:' + run['id'] + ':0')
            conn.execute("UPDATE prism_jobs SET available_at=now()+interval '1 minute' WHERE id=%s", (job['id'],))
        assert repository.get(job['id'])['status'] == 'queued'
        assert runs.get(run['id'])['active_job'] is None
        assert runs.cancel(run['id'])['state'] == 'cancelled'
        with pytest.raises(HTTPException) as cancelled:
            runs.submit_once('agent_chat', payload, 'agent-run:' + run['id'] + ':0')
        assert cancelled.value.status_code == 409
        assert runs.get(run['id'])['tokens'] == 3_000_000_000
        assert repository.get(job['id'])['status'] == 'cancelled'
    with db.connection() as conn:
        assert conn.execute('SELECT count(*) AS n FROM prism_outbox WHERE job_id=%s', (job['id'],)).fetchone()['n'] == 0


def test_pg_browser_heartbeat_and_expiry_are_owner_scoped_and_durable(cluster, monkeypatch):
    from app.cluster import db
    prepare(monkeypatch)
    workspace = 'agent-browser-' + uuid4().hex
    browser_session = uuid4()
    request = dict(request_id='request', request={'message': 'Report', 'context': {'page': 'builder'}})
    with scope('owner', workspace):
        attached = runs.start(runs.Start(**request, browser_session=browser_session))
        assert runs.update(attached['id'], attached['revision'], state='waiting_user')
    with scope('other', workspace):
        detached = runs.start(runs.Start(**request))
        assert runs.update(detached['id'], detached['revision'], state='waiting_user')
        heartbeat = runs.browser_heartbeat(runs.BrowserHeartbeat(browser_session=browser_session))
        assert heartbeat.headers['X-Prism-Browser-Runs'] == '0'
    with scope('owner', workspace):
        heartbeat = runs.browser_heartbeat(runs.BrowserHeartbeat(browser_session=browser_session))
        assert heartbeat.headers['X-Prism-Browser-Runs'] == '1'
    with db.connection() as conn:
        conn.execute("UPDATE prism_agent_browser_leases SET expires_at='2000-01-01T00:00:00+00:00' WHERE run_id=%s",
                     (attached['id'],))
    runs.expire_browser_runs()
    with scope('owner', workspace):
        saved = runs.get(attached['id'])
        assert saved['state'] == 'cancelled' and saved['error'] == runs.BROWSER_DISCONNECTED
    with scope('other', workspace):
        assert runs.get(detached['id'])['state'] == 'waiting_user'
