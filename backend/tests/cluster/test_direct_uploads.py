import json
from uuid import uuid4
import httpx
import pytest
from fastapi import HTTPException
from app.cluster.context import scope


def test_direct_upload_actual_s3_parts_scope_completion_and_retry(cluster, monkeypatch):
    from app.cluster import uploads
    monkeypatch.setenv('PRISM_DIRECT_UPLOAD_ENABLED','true')
    workspace=uuid4().hex
    content=b'category,value\na,10\nb,20\n'
    with scope('user',workspace):
        session=uploads.start(uploads.StartUpload(filename='facts.csv',size=len(content)))
        signed=uploads.part(session['id'],1)
        with httpx.Client(trust_env=False) as client:
            response=client.put(signed['url'],content=content)
        assert response.status_code==200,response.text
        response=uploads.complete(session['id'])
        assert response.status_code==202
        job=json.loads(response.body)
        again=json.loads(uploads.complete(session['id']).body)
        assert again['id']==job['id']
        with pytest.raises(HTTPException) as denied: uploads.part(session['id'],1)
        assert denied.value.status_code==409
    for actor,tenant in [('someone',workspace),('user','other-'+workspace)]:
        with scope(actor,tenant):
            with pytest.raises(HTTPException) as denied: uploads.read(session['id'])
            assert denied.value.status_code==404
    import time
    with cluster['client'](workspace) as client:
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            finished=client.get('/api/jobs/'+job['id']).json()
            if finished['status']=='succeeded': break
            assert finished['status'] not in {'failed','cancelled'},finished
            time.sleep(.15)
        else: pytest.fail('Direct upload ingestion timed out')
        assert client.get('/api/datasets/'+finished['result']['dataset_id']).json()['rows']==2


def test_direct_upload_missing_parts_abort_and_expiry(cluster,monkeypatch):
    from app.cluster import uploads,db
    monkeypatch.setenv('PRISM_DIRECT_UPLOAD_ENABLED','true')
    workspace=uuid4().hex
    with scope('user',workspace):
        session=uploads.start(uploads.StartUpload(filename='facts.csv',size=10))
        with pytest.raises(HTTPException) as missing: uploads.complete(session['id'])
        assert missing.value.status_code==409
        with pytest.raises(HTTPException) as wrong: uploads.part(session['id'],2)
        assert wrong.value.status_code==422
        assert uploads.abort(session['id'])['status']=='aborted'
        assert uploads.abort(session['id'])['status']=='aborted'
        with pytest.raises(HTTPException) as dead: uploads.part(session['id'],1)
        assert dead.value.status_code==410
        expired=uploads.start(uploads.StartUpload(filename='stale.csv',size=10))
        with db.connection() as conn:
            conn.execute("UPDATE prism_upload_sessions SET expires_at=now()-interval '1 second' WHERE id=%s",(expired['id'],))
        assert expired['id'] in uploads.expire_sessions()['expired_sessions']
        with db.connection() as conn:
            assert conn.execute('SELECT status FROM prism_upload_sessions WHERE id=%s',(expired['id'],)).fetchone()['status']=='open'
        assert expired['id'] in uploads.expire_sessions(dry_run=False)['expired_sessions']
        with db.connection() as conn:
            assert conn.execute('SELECT status FROM prism_upload_sessions WHERE id=%s',(expired['id'],)).fetchone()['status']=='aborted'
