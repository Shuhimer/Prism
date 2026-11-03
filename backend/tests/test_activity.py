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
