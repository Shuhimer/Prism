from datetime import timedelta
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import activity,accounts,storage
from app.main import app
from app.cluster.context import scope

@pytest.fixture
def catalog(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')

def test_history_tracks_templates_not_secrets_and_access(catalog):
    with TestClient(app) as client:
        client.post('/api/datasets/secret-dataset-id/chart?token=secret-token',json={'secret':'secret-body'})
        history=client.get('/api/admin/activity').json()['events']
        assert any(e['operation']=='POST /api/datasets/{identifier}/chart' for e in history)
        assert 'secret-' not in str(history)
        assert client.get('/api/admin/accounts').json()['accounts'][0]['last_seen_at']
        with scope('member','elsewhere'):
            with pytest.raises(HTTPException):activity.get_policy()

def test_policy_validation_revision_and_bounded_workspace_retention(catalog):
    accounts.me()
    with TestClient(app) as client:
        policy=client.get('/api/admin/log-policy').json()
        assert policy['activity_days']==90 and policy['audit_days']==365
        assert client.patch('/api/admin/log-policy',json={'activity_days':0,'audit_days':365,'revision':1}).status_code==422
        assert client.patch('/api/admin/log-policy',json={'activity_days':1,'audit_days':2,'revision':1}).status_code==200
        assert client.patch('/api/admin/log-policy',json={'activity_days':1,'audit_days':2,'revision':1}).status_code==409
    with scope('alice','a'):
        for _ in range(3):activity.record('request','POST /api/demo',200)
    with scope('bob','b'):activity.record('request','POST /api/demo',200)
    future=activity.now()+timedelta(days=100)
    with scope('alice','a'):
        report=activity.collect(instant=future)
        assert report['eligible']['prism_activity']==3 and not report['deleted']
        assert activity.collect(apply=True,instant=future,limit=2)['deleted']['prism_activity']==2
        assert activity.collect(apply=True,instant=future,limit=2)['deleted']['prism_activity']==1
    with scope('bob','b'):assert activity.collect(instant=future)['eligible']['prism_activity']==1


def test_job_retention_advances_protected_batch_without_moving_dry_run_cursor(catalog):
    import json
    accounts.me()
    old=(activity.now()-timedelta(days=100)).isoformat()
    future=activity.now()+timedelta(days=100)
    with accounts.connection(write=True) as conn:
        for identifier,kind in [('a','agent_insight'),('b','agent_insight'),('c','pivot')]:
            conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',(identifier,kind,'succeeded',old,old,'{}',None))
        conn.execute('INSERT INTO prism_local_dashboards VALUES (?,?,?,?,?,?,?)',
                     ('local','board','Board',json.dumps([{'insightRunId':'a'},{'insightRunId':'b'}]),1,'local',old))
    # The entire first page is protected, but the scheduler must keep scanning.
    for _ in range(2):
        assert activity.collect(instant=future,limit=2)['eligible']['operational_jobs']==0
    first=activity.collect(apply=True,instant=future,limit=2)
    assert first['deleted']['operational_jobs']==0
    with accounts.connection() as conn:
        policy=activity.policy_in(conn)
        assert policy['last_cleanup_at']<(future-timedelta(hours=1)).isoformat()
    second=activity.collect(apply=True,instant=future,limit=2,scheduled=True)
    assert second['deleted']['operational_jobs']==1
    with accounts.connection(write=True) as conn:
        assert [r['id'] for r in conn.execute('SELECT id FROM jobs ORDER BY id')]==['a','b']
        conn.execute("DELETE FROM prism_local_dashboards WHERE id='board'")
    # Wrapping revisits jobs that have since lost their saved references.
    assert activity.collect(apply=True,instant=future,limit=2)['deleted']['operational_jobs']==2


def test_frequent_access_skips_redundant_policy_work_but_keeps_timestamps(catalog,monkeypatch):
    accounts.me()
    instant=activity.now()
    monkeypatch.setattr(activity,'now',lambda:instant)
    original=activity.policy_in
    called=[]
    def policy(conn):
        called.append(1)
        return original(conn)
    monkeypatch.setattr(activity,'policy_in',policy)
    with scope('polling-user','polling-team'):
        activity.touch();activity.touch();activity.touch()
        assert len(called)==1
        instant+=timedelta(seconds=61)
        activity.touch()
        assert len(called)==2
        with accounts.connection() as conn:
            assert activity.access_times(conn,['polling-user'])['polling-user']==instant.isoformat()
