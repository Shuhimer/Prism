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
            if sql.startswith('INSERT OR REPLACE INTO job_dataset_pins'):raise RuntimeError('pin write failed')
            return self.connection.execute(sql,args)
    @contextmanager
    def failing_connection():
        with original() as conn:yield FailingPins(conn)
    monkeypatch.setattr(storage,'connect',failing_connection)
    with pytest.raises(RuntimeError,match='pin write failed'):
        jobs.start_job('existing','managed_refresh',lambda _:None,{})
    assert_slot_restored(queue)
    assert jobs.get('existing')['status']=='failed'
