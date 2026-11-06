"""Reservation ownership across failure, cancellation and stable child retries."""
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from app import agent_runs, jobs, storage
from app.features.jobs.resources import LocalAdmission


@pytest.fixture
def local_queue(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'resource-contract.sqlite')
    budget = LocalAdmission()
    monkeypatch.setattr(jobs, 'admission', budget)
    monkeypatch.setattr(jobs, 'PENDING', threading.BoundedSemaphore(1))
    monkeypatch.setattr(jobs, 'PREVIEW_PENDING', threading.BoundedSemaphore(1))
    return budget


def free_slot(kind):
    semaphore = jobs.pending(kind)
    assert semaphore.acquire(blocking=False), 'reservation leaked'
    assert not semaphore.acquire(blocking=False), 'reservation released more than once'
    semaphore.release()


class HeldExecutor:
    def submit(self, work):
        self.work = work


def test_pin_failure_returns_weight_and_queue_before_creation(local_queue, monkeypatch):
    def fail(_):
        raise RuntimeError('pin capture unavailable')
    monkeypatch.setattr(storage, 'capture_pins', fail)
    with pytest.raises(RuntimeError, match='pin capture'):
        jobs.submit('upload', lambda: pytest.fail('Must not execute'))
    assert local_queue.snapshot()['reserved_units'] == {'preview': 0, 'batch': 0}
    free_slot('upload')
    with storage.connect() as conn:
        assert conn.execute('SELECT count(*) FROM jobs').fetchone()[0] == 0


def test_cancelled_preview_releases_only_its_own_lane(local_queue, monkeypatch):
    held = HeldExecutor()
    monkeypatch.setattr(jobs, 'PREVIEW_EXECUTOR', held)
    keep_batch = local_queue.reserve('analysis', ('local', 'other'))
    try:
        job = jobs.submit('connection_test', lambda: pytest.fail('Cancelled work must not run'))
        assert local_queue.snapshot()['reserved_units'] == {'preview': 1, 'batch': 2}
        with storage.connect() as conn:
            conn.execute("UPDATE jobs SET status='cancelled' WHERE id=?", (job['id'],))
        held.work()
        assert local_queue.snapshot()['reserved_units'] == {'preview': 0, 'batch': 2}
        free_slot('connection_test')
        free_slot('analysis')
    finally:
        keep_batch()


def test_post_dispatch_read_failure_keeps_credits_until_worker_finishes(local_queue, monkeypatch):
    held = HeldExecutor()
    monkeypatch.setattr(jobs, 'EXECUTOR', held)
    with monkeypatch.context() as patch:
        def denied(_):
            raise HTTPException(403, 'Access revoked after dispatch')
        patch.setattr(jobs, 'get', denied)
        with pytest.raises(HTTPException):
            jobs.submit('analysis', lambda: {'value': 1})
    # The job exists and owns its slot despite the caller losing the response.
    assert local_queue.snapshot()['reserved_units']['batch'] == 2
    assert not jobs.PENDING.acquire(blocking=False)
    held.work()
    assert local_queue.snapshot()['reserved_units']['batch'] == 0
    free_slot('analysis')


def test_stable_child_capacity_rejection_can_retry_same_key(local_queue, monkeypatch):
    monkeypatch.setenv('PRISM_LOCAL_BATCH_UNITS', '4')
    held = HeldExecutor()
    monkeypatch.setattr(jobs, 'EXECUTOR', held)
    release = local_queue.reserve('join', ('local', 'someone'))
    calls = []
    try:
        with pytest.raises(HTTPException) as error:
            agent_runs.submit_once('prepare', {}, 'stable-capacity-key', lambda: calls.append(1) or {'id': 'derived'})
        assert error.value.status_code == 503
        assert error.value.headers['X-Prism-Error-Code'] == 'queue_capacity'
        with storage.connect() as conn:
            assert conn.execute('SELECT count(*) FROM jobs').fetchone()[0] == 0
        free_slot('prepare')
    finally:
        release()
    created = agent_runs.submit_once('prepare', {}, 'stable-capacity-key', lambda: calls.append(1) or {'id': 'derived'})
    held.work()
    replay = agent_runs.submit_once('prepare', {}, 'stable-capacity-key', lambda: pytest.fail('Completed child must not rerun'))
    assert replay['id'] == created['id'] and replay['status'] == 'succeeded'
    assert calls == [1]
    assert local_queue.snapshot()['reserved_units']['batch'] == 0
    free_slot('prepare')


def test_preview_executor_rejection_restores_credits_and_own_slot(local_queue, monkeypatch):
    class ClosedExecutor:
        def submit(self, _): raise RuntimeError('preview executor closed')
    monkeypatch.setattr(jobs, 'PREVIEW_EXECUTOR', ClosedExecutor())
    with pytest.raises(RuntimeError, match='preview executor'):
        jobs.submit('connection_test', lambda: None)
    assert local_queue.snapshot()['reserved_units'] == {'preview': 0, 'batch': 0}
    free_slot('connection_test')
    free_slot('analysis')
    with storage.connect() as conn:
        assert conn.execute('SELECT status FROM jobs').fetchall() == [('failed',)]


def test_concurrent_release_is_once_and_snapshot_contains_no_identity(local_queue):
    release = local_queue.reserve('analysis', ('private-workspace', 'private-user'))
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: release(), range(50)))
    snapshot = local_queue.snapshot()
    assert snapshot['reserved_units'] == {'preview': 0, 'batch': 0}
    assert 'private-workspace' not in str(snapshot) and 'private-user' not in str(snapshot)
    assert not local_queue.owners


def test_distribution_cancel_releases_reservations_before_executor_drain(local_queue,monkeypatch):
    held=HeldExecutor();monkeypatch.setattr(jobs,'PREVIEW_EXECUTOR',held)
    calls=[]
    job=jobs.submit('distribution',lambda:calls.append('must not execute'))
    assert jobs.cancel_agent(job['id'])['status']=='cancelled'
    assert local_queue.snapshot()['reserved_units']['preview']==0
    free_slot('distribution')
    held.work()
    assert not calls
    free_slot('distribution')
