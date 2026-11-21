"""Durable run state, ownership, concurrency and local job recovery contracts."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import threading
import time

import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app import agent, agent_runs as runs, jobs, storage
from app.cluster.context import identity, scope


@pytest.fixture
def run_source(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'runs.sqlite3')
    monkeypatch.setenv('PRISM_AI_BASE_URL', 'http://localhost/v1')
    monkeypatch.setenv('PRISM_AI_API_KEY', 'run-fixture-key')
    monkeypatch.setenv('PRISM_AI_MODEL', 'run-fixture-model')
    return storage.save('Run fixture', pd.DataFrame({'x': range(40), 'group': ['a', 'b'] * 20}))['id']


def request(dataset, request_id='run-request'):
    return runs.Start(request_id=request_id, request={'message': 'Create report', 'context': {'page': 'builder', 'dataset_id': dataset}, 'apply_changes': True})


def seed(dataset, monkeypatch, **fields):
    with monkeypatch.context() as patch:
        patch.setattr(runs, 'advance', lambda *_: None)
        result = runs.start(request(dataset))
    if fields:
        assert runs.update(result['id'], result['revision'], **fields)
    return runs.get(result['id'])


def wait(predicate, message='condition', timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(.01)
    pytest.fail('Timed out waiting for ' + message)


def test_start_replay_owner_scope_and_payload_conflict(run_source, monkeypatch):
    monkeypatch.setattr(runs, 'advance', lambda *_: None)
    first = runs.start(request(run_source))
    assert runs.start(request(run_source))['id'] == first['id']
    assert runs.listing(20)['runs'][0]['id'] == first['id']
    assert '_dataset_pins' not in first['request'] and '_original_hash' not in first['request']
    changed = request(run_source)
    changed.request['message'] = 'Different task'
    with pytest.raises(HTTPException) as conflict:
        runs.start(changed)
    assert conflict.value.status_code == 409
    for subject, workspace in [('other', 'local'), ('local', 'other')]:
        with scope(subject, workspace):
            with pytest.raises(HTTPException) as hidden:
                runs.get(first['id'])
            assert hidden.value.status_code == 404
            assert runs.listing(20)['runs'] == []


def test_question_duplicate_answer_is_atomic_and_reloaded(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='waiting_user', reply={'question': {'id': 'q1', 'question': 'Audience?', 'options': ['Management']}})
    monkeypatch.setattr(runs, 'advance', lambda *_: None)
    barrier = threading.Barrier(2)
    def answer():
        barrier.wait()
        return runs.answer(row['id'], runs.Answer(question_id='q1', answer=' Management '))
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda _: answer(), range(2)))
    assert all(reply['state'] == 'queued' for reply in replies)
    restored = runs.get(row['id'])
    assert restored['phase'] == 1
    assert restored['request']['user_answers'] == [{'question_id': 'q1', 'question': 'Audience?', 'answer': ' Management ' }]
    with pytest.raises(HTTPException) as conflict:
        runs.answer(row['id'], runs.Answer(question_id='q1', answer='Analysts'))
    assert conflict.value.status_code == 409
    assert runs.get(row['id'])['phase'] == 1


@pytest.mark.parametrize('answer',[' ', '\t\n'])
def test_run_answer_rejects_whitespace_only(answer):
    with pytest.raises(ValidationError):runs.Answer(question_id='q1',answer=answer)

def test_live_progress_retains_previous_phase_without_duplicate_events(run_source,monkeypatch):
    plan={'id':'plan','phase':'plan','summary':'Inspect then analyze'}
    current={'id':'current','phase':'model','summary':'Working'}
    row=seed(run_source,monkeypatch,state='running',active_job='phase-job',reply={'progress':[plan]})
    monkeypatch.setattr(runs,'advance',lambda *_:None)
    monkeypatch.setattr(jobs,'get',lambda _: {'status':'running','result':{'progress':[plan,current]}})
    assert runs.read_run(row['id'])['reply']['progress']==[plan,current]
    merged=runs.merge({'service_changes':['profile.update'],'service_jobs':[{'id':'job','status':'queued'}],'progress':[plan]}, {'service_jobs':[{'id':'job','status':'succeeded'}],'progress':[plan,current]})
    assert merged['service_changes']==['profile.update']
    assert merged['service_jobs']==[{'id':'job','status':'succeeded'}]
    assert merged['progress']==[plan,current]

def test_service_jobs_are_reauthorized_when_history_is_opened(run_source,monkeypatch):
    row=seed(run_source,monkeypatch,state='completed')
    assert runs.update(row['id'],row['revision'],reply={'service_jobs':[{'id':'removed-job','status':'queued'}]})
    def denied(_):raise HTTPException(404,'Job unavailable')
    monkeypatch.setattr(jobs,'get',denied)
    with pytest.raises(HTTPException) as error:runs.get(row['id'])
    assert error.value.status_code==404


def test_revision_cas_prevents_late_worker_overwriting_cancel(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='running')
    assert runs.update(row['id'], row['revision'], state='cancelled')
    assert not runs.update(row['id'], row['revision'], state='ready', reply={'proposals': [{'title': 'late'}]})
    assert runs.get(row['id'])['state'] == 'cancelled'
    with active(row['id']):
        with pytest.raises(HTTPException):
            runs.reserve(100)
        with pytest.raises(HTTPException):
            runs.tool_key('analysis', {'identifier': run_source})


@contextmanager
def active(identifier, phase=0):
    token = runs.ACTIVE.set(identifier)
    phase_token = runs.PHASE.set(phase)
    try:
        yield
    finally:
        runs.ACTIVE.reset(token)
        runs.PHASE.reset(phase_token)


def test_budget_atomic_reservation_and_usage_reconciliation(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='running')
    monkeypatch.setattr(runs, 'limits', lambda: {'calls': 5, 'tokens': 1000, 'retention_days': 30})
    def reserve(_):
        with active(row['id']):
            try:
                runs.reserve(100)
                runs.reconcile_usage(100, {'total_tokens': 40})
                return True
            except HTTPException as error:
                assert error.status_code == 429
                return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(reserve, range(16)))
    restored = runs.get(row['id'])
    assert sum(results) == restored['calls'] == 5
    assert restored['tokens'] == 200


def test_child_job_submission_replays_one_local_result(run_source, monkeypatch):
    seed(run_source, monkeypatch)
    entered, release = threading.Event(), threading.Event()
    calls = []
    def produce():
        calls.append((identity().subject, identity().workspace))
        entered.set()
        assert release.wait(5)
        return {'id': run_source}
    try:
        with scope('owner', 'local'):
            first = runs.submit_once('prepare', {'identifier': run_source}, 'stable-child-step', produce)
            assert entered.wait(5)
            second = runs.submit_once('prepare', {'identifier': run_source}, 'stable-child-step', produce)
        assert first['id'] == second['id']
    finally:
        release.set()
    wait(lambda: jobs.get(first['id'])['status'] == 'succeeded', 'child completion')
    third = runs.submit_once('prepare', {'identifier': run_source}, 'stable-child-step', produce)
    assert third['id'] == first['id'] and third['status'] == 'succeeded'
    assert calls == [('owner', 'local')]


def test_local_restart_pauses_interrupted_run_without_reexecuting(run_source, monkeypatch):
    row = seed(run_source, monkeypatch)
    with storage.connect() as conn:
        jobs.create_job(conn, 'interrupted', 'agent_chat')
        conn.execute("UPDATE jobs SET status='running' WHERE id='interrupted'")
    assert runs.update(row['id'], row['revision'], state='running', active_job='interrupted')
    jobs.recover_interrupted()
    runs.advance(row['id'])
    restored = runs.get(row['id'])
    assert restored['state'] == 'paused' and restored['error']
    assert restored['active_job'] == 'interrupted'
    runs.advance(row['id'])
    assert runs.get(row['id'])['state'] == 'paused'


def test_local_worker_restores_run_context_and_completes(run_source, monkeypatch):
    seen = []
    def provider(*_):
        seen.append((runs.ACTIVE.get(), identity().subject, identity().workspace))
        return {'content': 'No changes required.'}
    monkeypatch.setattr(agent, 'provider', provider)
    with scope('analyst', 'local'):
        result = runs.start(request(run_source))
        def finished():
            runs.advance(result['id'])
            row = runs.get(result['id'])
            return row if row['state'] == 'completed' else None
        restored = wait(finished, 'run completion')
    assert seen and all(item == (result['id'], 'analyst', 'local') for item in seen)
    assert restored['reply']['message']


def test_cancel_cannot_be_lost_to_concurrent_advance(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='running')
    entered = threading.Event()
    def cancel():
        entered.set()
        return runs.cancel(row['id'])
    with ThreadPoolExecutor(max_workers=1) as pool:
        # Hold the actual SQLite writer lock while a second thread tries to cancel.
        # The cancellation must observe the newly committed phase, not lose its CAS.
        with runs.connection(write=True) as conn:
            future = pool.submit(cancel)
            assert entered.wait(5)
            assert not future.done()
            conn.execute("UPDATE prism_agent_runs SET state='ready',revision=revision+1 WHERE id=?", (row['id'],))
        result = future.result(timeout=10)
    assert result['state'] == 'cancelled'
    assert runs.get(row['id'])['state'] == 'cancelled'


def test_existing_step_result_can_replay_when_queue_is_full(run_source, monkeypatch):
    seed(run_source, monkeypatch)
    first = runs.submit_once('prepare', {'identifier': run_source}, 'completed-child', lambda: {'id': run_source})
    wait(lambda: jobs.get(first['id'])['status'] == 'succeeded')
    class FullQueue:
        def acquire(self, **_): return False
        def release(self): pytest.fail('An unreserved queue slot must not be released')
    monkeypatch.setattr(jobs, 'PENDING', FullQueue())
    replay = runs.submit_once('prepare', {'identifier': run_source}, 'completed-child', lambda: pytest.fail('Already completed'))
    assert replay['id'] == first['id'] and replay['status'] == 'succeeded'


def test_old_phase_cannot_reserve_budget_or_submit_more_tools(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='running', phase=2)
    with pytest.raises(HTTPException) as stale:
        with runs.execution(row['id'], 1):
            pytest.fail('A stale phase must not execute')
    assert stale.value.status_code == 409
    with runs.execution(row['id'], 2):
        assert runs.tool_key('analysis', {'identifier': run_source})
        assert runs.update(row['id'], row['revision'], state='running', phase=3)
        for operation in (lambda: runs.reserve(100), lambda: runs.tool_key('analysis', {'identifier': run_source})):
            with pytest.raises(HTTPException) as changed:
                operation()
            assert changed.value.status_code == 409
    assert runs.get(row['id'])['calls'] == 0


def test_start_invalid_request_is_422_not_internal_error(run_source):
    with pytest.raises(HTTPException) as invalid:
        runs.start(runs.Start(request_id='invalid', request={'message': '', 'context': {'page': 'builder'}}))
    assert invalid.value.status_code == 422


def test_stable_tool_key_ignores_parent_phase_but_respects_inputs(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='running')
    payload = {'identifier': run_source, 'spec': {'features': ['x']}}
    with runs.execution(row['id'], 0):
        key = runs.tool_key('analysis', payload)
    assert runs.update(row['id'], row['revision'], phase=1)
    with runs.execution(row['id'], 1):
        assert runs.tool_key('analysis', payload) == key
        assert runs.tool_key('analysis', {**payload, 'spec': {'features': ['x'], 'seed': 9}}) != key


def test_scheduler_denied_runs_do_not_starve_later_work(run_source, monkeypatch):
    from datetime import datetime, timedelta, timezone
    row = seed(run_source, monkeypatch)
    stamp = datetime.now(timezone.utc) - timedelta(hours=1)
    with runs.connection(write=True) as conn:
        conn.execute('DELETE FROM prism_agent_runs')
        for index in range(101):
            identifier = f'denied-{index}' if index < 100 else 'allowed-last'
            updated = (stamp + timedelta(seconds=index)).isoformat()
            conn.execute('INSERT INTO prism_agent_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (identifier, 'local', 'local', runs.dump(row['request']), '{}', 'queued', 0, None, 1, 0, 0, None, updated, updated))
    seen = []
    def advance(identifier):
        seen.append(identifier)
        if identifier.startswith('denied-'):
            raise HTTPException(403, 'No longer authorized')
    monkeypatch.setattr(runs, 'advance', advance)
    runs.tick()
    runs.tick()
    assert 'allowed-last' in seen


def test_model_change_pauses_without_fallback_or_new_job(run_source, monkeypatch):
    row = seed(run_source, monkeypatch)
    monkeypatch.setenv('PRISM_AI_MODEL', 'unexpected-fallback')
    monkeypatch.setattr(runs, 'submit_once', lambda *_args, **_kwargs: pytest.fail('Changed model must not be called'))
    runs.advance(row['id'])
    restored = runs.get(row['id'])
    assert restored['state'] == 'paused'
    assert 'model' in restored['error'].lower()
    assert restored['calls'] == 0


def test_membership_revocation_blocks_question_and_run_contents(run_source, monkeypatch):
    from app import accounts
    row = seed(run_source, monkeypatch, state='waiting_user', reply={'question': {'id': 'q', 'question': 'Private question', 'options': []}})
    with accounts.connection(write=True) as conn:
        conn.execute("UPDATE prism_accounts SET status='suspended' WHERE workspace='local' AND subject='local'")
    for operation in (lambda: runs.get(row['id']), lambda: runs.answer(row['id'], runs.Answer(question_id='q', answer='Yes')), lambda: runs.listing(20)):
        with pytest.raises(HTTPException) as denied:
            operation()
        assert denied.value.status_code == 403
    with runs.connection() as conn:
        saved = runs.read(conn, row['id'])
    assert saved['state'] == 'waiting_user' and not saved['request']['user_answers']


def test_paused_resume_advances_phase_and_preserves_answers(run_source, monkeypatch):
    row = seed(run_source, monkeypatch, state='paused')
    spec = {**row['request'], 'user_answers': [{'question_id': 'q', 'question': 'Audience?', 'answer': 'Management'}], 'task_summary': 'Verified facts'}
    assert runs.update(row['id'], row['revision'], request=spec)
    monkeypatch.setattr(runs, 'advance', lambda *_: None)
    resumed = runs.resume(row['id'])
    assert resumed['state'] == 'queued' and resumed['phase'] == 1
    assert resumed['request']['user_answers'][0]['answer'] == 'Management'
    assert resumed['request']['task_summary'] == 'Verified facts'
    with pytest.raises(HTTPException) as duplicate:
        runs.resume(row['id'])
    assert duplicate.value.status_code == 409


def test_saved_context_preserves_explicit_ui_fields_without_added_chart_defaults(run_source, monkeypatch):
    monkeypatch.setattr(runs, 'advance', lambda *_: None)
    original = {'page': 'builder', 'dataset_id': run_source, 'chart': {'kind': 'bar', 'x': 'group', 'y': 'x', 'title': 'Group totals'}, 'filters': []}
    created = runs.start(runs.Start(request_id='sparse-ui-context', request={'message': 'Create report', 'context': original}))
    assert created['request']['context'] == original
    restored = runs.public(runs.get(created['id']))
    assert restored['request']['context'] == original
    # Execution still validates/fills defaults when reading the saved request.
    validated = agent.ChatRequest.model_validate(restored['request'])
    assert validated.context.chart.max_points == 5000
    assert 'board_id' not in restored['request']['context']
