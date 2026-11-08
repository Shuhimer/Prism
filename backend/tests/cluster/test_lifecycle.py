"""Real object deletion protection and tenant-safe operational counters."""
from datetime import datetime,timedelta,timezone
from uuid import uuid4
import pytest
from psycopg.types.json import Jsonb
from app.cluster import db,blobs,maintenance,metrics
from app.cluster.context import scope
from ..support.cluster_database import gc_database


def test_gc_dry_run_apply_and_active_workspace_protection(cluster,monkeypatch,gc_database):
    workspace='gc-'+uuid4().hex
    with scope('operator',workspace):
        prefix=blobs.prefix();client=blobs.client();bucket=blobs.bucket()
        keys={kind:prefix+'data/'+kind for kind in ('orphan','referenced','active')}
        inbox=prefix+'inbox/operator-file'
        for key in [*keys.values(),inbox]: client.put_object(Bucket=bucket,Key=key,Body=b'gc-test')
        job=uuid4().hex
        with db.connection() as conn:
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,result) VALUES (%s,%s,'operator','export','{}','gc','succeeded',%s)",(job,workspace,Jsonb({'nested':{'object':{'key':keys['referenced']}}})))
        future=datetime.now(timezone.utc)+timedelta(days=2)
        dry=maintenance.collect(now=future,limit=1000,workspace=workspace)
        assert keys['orphan'] in {row['key'] for row in dry['candidates']}
        assert keys['referenced'] not in {row['key'] for row in dry['candidates']}
        assert inbox not in {row['key'] for row in dry['candidates']}
        assert client.head_object(Bucket=bucket,Key=keys['orphan'])['ContentLength']==7
        active=uuid4().hex
        with db.connection() as conn:
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,lease_until) VALUES (%s,%s,'operator','demo','{}','gc','running',now()+interval '1 hour')",(active,workspace))
        blocked=maintenance.collect(apply=True,now=future,limit=1000,workspace=workspace)
        assert not any(key in blocked['deleted'] for key in keys.values())
        with db.connection() as conn: conn.execute("UPDATE prism_jobs SET status='failed' WHERE id=%s",(active,))
        transactions=[];original=maintenance.references
        def checked(conn,*args,**kwargs):
            transactions.append(str(conn.execute('SELECT pg_current_xact_id() AS id').fetchone()['id']))
            return original(conn,*args,**kwargs)
        monkeypatch.setattr(maintenance,'references',checked)
        applied=maintenance.collect(apply=True,now=future,limit=1000,workspace=workspace)
        assert len(transactions)>=2 and len(set(transactions))==len(transactions),applied
        assert applied['max_lock_seconds']>0 and applied['deferred']==0
        assert keys['orphan'] in applied['deleted']
        assert keys['active'] in applied['deleted']
        assert client.head_object(Bucket=bucket,Key=keys['referenced'])['ContentLength']==7
        assert client.head_object(Bucket=bucket,Key=inbox)['ContentLength']==7


def test_workspace_metrics_do_not_include_other_tenant(cluster):
    workspace='metrics-'+uuid4().hex
    with db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,created_at) VALUES (%s,%s,'operator','demo','{}','metrics','queued',now()-interval '10 minutes')",(uuid4().hex,workspace))
    with cluster['client'](workspace) as client:
        response=client.get('/api/operations')
        assert response.status_code==200,response.text
        value=response.json()
        assert value['jobs']['queued']==1
        assert any(alert['metric']=='oldest_queued_seconds' for alert in value['alerts'])
        assert 'disk_free_bytes' not in value
    with cluster['client']('other-'+workspace) as client:
        assert client.get('/api/operations').json()['jobs']=={}
    with db.connection() as conn: conn.execute("UPDATE prism_jobs SET status='failed' WHERE workspace=%s",(workspace,))
