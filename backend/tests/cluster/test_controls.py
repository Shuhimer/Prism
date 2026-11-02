"""Real PostgreSQL cancellation/fencing and shared admission limits."""
from uuid import uuid4
import pytest
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from app.cluster import db,repository
from app.cluster.context import scope,Attempt


def insert_job(workspace,status):
    identifier=uuid4().hex
    with db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,attempt,lease_until) VALUES (%s,%s,'alice','demo',%s,'test',%s,1,now()+interval '90 seconds')",(identifier,workspace,Jsonb({}),status))
    return identifier


def test_cancellation_blocks_claim_and_stale_publication(cluster):
    workspace='control-'+uuid4().hex
    for status in ['queued','running']:
        identifier=insert_job(workspace,status)
        with scope('alice',workspace,Attempt(identifier,1,uuid4().hex)):
            assert repository.cancel(identifier)['status']=='cancelled'
            assert repository.cancel(identifier)['status']=='cancelled'
            assert repository.claim(identifier) is None
            assert repository.heartbeat(identifier,1) is False
            with pytest.raises(repository.LostLease): repository.finish(identifier,1,result={'value':'stale'})
        with scope('alice','other-workspace'):
            with pytest.raises(HTTPException) as denied: repository.cancel(identifier)
            assert denied.value.status_code==404


def test_finished_result_is_not_erased_by_cancel(cluster):
    workspace='control-'+uuid4().hex
    identifier=insert_job(workspace,'succeeded')
    with db.connection() as conn: conn.execute('UPDATE prism_jobs SET result=%s WHERE id=%s',(Jsonb({'value':42}),identifier))
    with scope('alice',workspace):
        row=repository.cancel(identifier)
        assert row['status']=='succeeded' and row['result']=={'value':42}


def test_global_admission_has_retry_after(cluster,monkeypatch):
    monkeypatch.setenv('PRISM_GLOBAL_MAX_JOBS','0')
    with scope('alice','control-'+uuid4().hex):
        with pytest.raises(HTTPException) as denied: repository.submit('demo',{})
        assert denied.value.status_code==429 and denied.value.headers['Retry-After']=='5'
