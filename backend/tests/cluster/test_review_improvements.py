from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from app import accounts
from app.cluster import db,scheduling,component_progress
from app.cluster.context import scope
from ..support.cluster_database import database


def test_independent_feature_writes_share_gate_but_revocation_is_exclusive(database):
    entered=Event();release=Event()
    def hold():
        with scope('actor','lock-team'),accounts.connection(write=True,resource='connectors'):
            entered.set();assert release.wait(10)
    def unrelated():
        with scope('actor','lock-team'),accounts.connection(write=True,resource='metrics'):return True
    def revoke():
        with scope('admin','lock-team'),accounts.connection(write=True):return True
    with ThreadPoolExecutor(max_workers=3) as pool:
        first=pool.submit(hold);assert entered.wait(2)
        assert pool.submit(unrelated).result(timeout=2)
        second=pool.submit(revoke)
        assert not second.done()
        release.set();first.result(timeout=2);assert second.result(timeout=2)


def test_scheduler_progress_exposes_stall_independently(database):
    with db.connection() as conn:component_progress.migrate(conn)
    component_progress.mark('running')
    with db.connection() as conn:
        conn.execute("UPDATE prism_component_progress SET attempted_at=now()-interval '120 seconds'")
        value=component_progress.snapshot(conn)
    assert value['source_scheduler_stale']==1 and value['source_scheduler_stalled_replicas']==1
    component_progress.mark('succeeded')
    with db.connection() as conn:assert component_progress.snapshot(conn)['source_scheduler_stale']==0


def test_more_than_1000_blocked_candidates_do_not_hide_runnable_job(database,monkeypatch):
    monkeypatch.setenv('PRISM_BATCH_UNITS','1')
    # scheduling.resource_capacity uses PRISM_BATCH_RUNNING_UNITS.
    monkeypatch.setattr(scheduling,'resource_capacity',lambda kind:1 if kind=='prepare' else 8)
    with db.connection() as conn:
        for i in range(1001):
            conn.execute("INSERT INTO prism_jobs (id,workspace,actor,kind,payload,request_hash,status,created_at,updated_at) VALUES (%s,'blocked',%s,'prepare','{}','fixture','queued',now()-interval '1 hour',now())",(f'blocked-{i}',f'actor-{i}'))
            conn.execute("INSERT INTO prism_outbox(job_id,queue,available_at) VALUES (%s,'prism.batch',now())",(f'blocked-{i}',))
        conn.execute("INSERT INTO prism_jobs (id,workspace,actor,kind,payload,request_hash,status) VALUES ('runnable','ready','actor','chart','{}','fixture','queued')")
        conn.execute("INSERT INTO prism_outbox(job_id,queue,available_at) VALUES ('runnable','prism.interactive',now())")
        result=scheduling.dispatch_rows(conn,limit=1)
        assert [r['job_id'] for r in result]==['runnable']
