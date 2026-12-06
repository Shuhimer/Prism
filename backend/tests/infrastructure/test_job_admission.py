"""Admission failures must not exhaust the bounded local queue or leave queued ghosts."""
from contextlib import contextmanager
import threading
import pytest
from app import jobs,storage

@pytest.fixture
def queue(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'queue.sqlite')
    monkeypatch.setattr(jobs,'PENDING',threading.BoundedSemaphore(1))
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    return jobs.PENDING


def assert_slot_restored(queue):
    assert queue.acquire(blocking=False), 'queue slot leaked'
    assert not queue.acquire(blocking=False), 'queue slot released twice'
    queue.release()


@pytest.mark.parametrize('direct',[True,False])
def test_executor_rejection_marks_job_failed_and_releases_slot(queue,monkeypatch,direct):
    class ClosedExecutor:
        def submit(self,_):raise RuntimeError('executor unavailable')
    monkeypatch.setattr(jobs,'EXECUTOR',ClosedExecutor())
    with pytest.raises(RuntimeError,match='executor unavailable'):
        if direct:
            with storage.connect() as conn:jobs.create_job(conn,'existing','managed_refresh')
            jobs.start_job('existing','managed_refresh',lambda _:None,{})
        else:jobs.submit('upload',lambda:None)
    assert_slot_restored(queue)
    with storage.connect() as conn:
        states=conn.execute('SELECT status FROM jobs').fetchall()
    assert states==[('failed',)]


def test_pin_persistence_failure_releases_direct_admission(queue,monkeypatch):
    with storage.connect() as conn:jobs.create_job(conn,'existing','managed_refresh')
    original=storage.connect
    class FailingPins:
        def __init__(self,connection):self.connection=connection
        def execute(self,sql,args=()):
            if sql.startswith('INSERT') and 'INTO job_dataset_pins' in sql:raise RuntimeError('pin write failed')
            return self.connection.execute(sql,args)
    @contextmanager
    def failing_connection():
        with original() as conn:yield FailingPins(conn)
    monkeypatch.setattr(storage,'connect',failing_connection)
    with pytest.raises(RuntimeError,match='pin write failed'):
        jobs.start_job('existing','managed_refresh',lambda _:None,{})
    assert_slot_restored(queue)
    assert jobs.get('existing')['status']=='failed'


def test_capacity_rejection_is_retryable_only_before_job_creation(queue,monkeypatch):
    from fastapi import HTTPException
    assert queue.acquire(blocking=False)
    monkeypatch.setattr(storage,'capture_pins',lambda _:pytest.fail('must not resolve data before admission'))
    try:
        with pytest.raises(HTTPException) as caught:
            jobs.submit('analysis',lambda:pytest.fail('must not execute'))
        assert caught.value.status_code==503
        assert caught.value.headers=={'Retry-After':'2','X-Prism-Error-Code':'queue_capacity'}
        with storage.connect() as conn:
            assert conn.execute('SELECT count(*) FROM jobs').fetchone()[0]==0
    finally:queue.release()


def test_existing_job_failure_is_not_marked_as_retryable_admission(queue):
    from fastapi import HTTPException
    with storage.connect() as conn:jobs.create_job(conn,'existing','managed_refresh')
    assert queue.acquire(blocking=False)
    try:
        with pytest.raises(HTTPException) as caught:
            jobs.start_job('existing','managed_refresh',lambda:None)
        assert not caught.value.headers or 'X-Prism-Error-Code' not in caught.value.headers
        assert jobs.get('existing')['status']=='failed'
    finally:queue.release()


def test_weighted_rejection_creates_no_job_and_returns_slot(queue, monkeypatch):
    from app.features.jobs.resources import LocalAdmission
    from app.cluster.context import identity
    from fastapi import HTTPException
    budget=LocalAdmission()
    monkeypatch.setattr(jobs,'admission',budget)
    monkeypatch.setenv('PRISM_LOCAL_BATCH_UNITS','4')
    who=identity()
    release=budget.reserve('join',(who.workspace,who.subject))
    try:
        with pytest.raises(HTTPException) as caught:jobs.submit('analysis',lambda:None)
        assert caught.value.headers['X-Prism-Error-Code']=='queue_capacity'
        with storage.connect() as conn:assert conn.execute('SELECT count(*) FROM jobs').fetchone()[0]==0
        assert_slot_restored(queue)
    finally:release()


def test_preview_can_finish_while_batch_is_blocked(queue, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.features.jobs.resources import LocalAdmission
    monkeypatch.setattr(jobs,'admission',LocalAdmission())
    started=threading.Event(); finish=threading.Event(); preview_done=threading.Event()
    def heavy():
        started.set();assert finish.wait(5);return {'id':'heavy-result'}
    with ThreadPoolExecutor(max_workers=1) as executor,ThreadPoolExecutor(max_workers=1) as previews:
        monkeypatch.setattr(jobs,'EXECUTOR',executor)
        monkeypatch.setattr(jobs,'PREVIEW_EXECUTOR',previews)
        monkeypatch.setattr(jobs,'PREVIEW_PENDING',threading.BoundedSemaphore(1))
        try:
            jobs.submit('upload',heavy)
            assert started.wait(2)
            jobs.submit('connection_test',lambda:preview_done.set() or {'ok':True})
            assert preview_done.wait(2)
        finally:finish.set()
    assert_slot_restored(queue)
    assert not any(jobs.admission.snapshot()['reserved_units'].values())


def test_per_identity_budget_and_idempotent_release(monkeypatch):
    from app.features.jobs.resources import LocalAdmission
    from fastapi import HTTPException
    budget=LocalAdmission()
    monkeypatch.setenv('PRISM_LOCAL_OWNER_MAX_JOBS','1')
    one=budget.reserve('analysis',('space','alice'))
    with pytest.raises(HTTPException):budget.reserve('analysis',('space','alice'))
    two=budget.reserve('analysis',('space','bob'))
    preview=budget.reserve('connection_test',('space','alice'))
    one();one();two();preview()
    assert budget.snapshot()['reserved_units']=={'batch':0,'preview':0}


def test_local_capacity_status_requires_admin(queue,monkeypatch):
    from app.cluster.metrics import capacity_status
    from app import accounts
    from fastapi import HTTPException
    monkeypatch.setattr(accounts,'require_admin',lambda:None)
    value=capacity_status()
    assert value['scope']=='local_process'
    assert value['cost_basis']=='operation_class_credits_not_memory_limit'
    def denied():raise HTTPException(403,'admin only')
    monkeypatch.setattr(accounts,'require_admin',denied)
    with pytest.raises(HTTPException):capacity_status()


def test_impossible_weight_is_not_retryable(monkeypatch):
    from app.features.jobs.resources import LocalAdmission
    from fastapi import HTTPException
    monkeypatch.setenv('PRISM_LOCAL_BATCH_UNITS','1')
    with pytest.raises(HTTPException) as caught:LocalAdmission().reserve('join',('space','actor'))
    assert caught.value.status_code==422 and not caught.value.headers
