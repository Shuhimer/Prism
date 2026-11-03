import json
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from app import accounts,assets,storage,activity
from app.main import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    with TestClient(app) as client:yield client

def test_bounded_dashboard_versions_restore_trash_and_purge(client):
    first=client.put('/api/dashboards/board',json={'name':'V1','widgets':[]}).json()
    assert first['revision']==1
    assert client.patch('/api/assets/policy',json={'history_count':2,'trash_days':1,'revision':1}).status_code==200
    for version in range(2,5):
        result=client.put('/api/dashboards/board',json={'name':f'V{version}','widgets':[],'revision':version-1})
        assert result.status_code==200,result.text
    history=client.get('/api/assets/dashboard/board/history').json();assert len(history)==2
    restored=client.post('/api/assets/dashboard/board/history/'+history[-1]['id']+'/restore',json={'revision':4})
    assert restored.status_code==200 and restored.json()['name']=='V2'
    assert client.post('/api/assets/dashboard/board/history/'+history[0]['id']+'/restore',json={'revision':4}).status_code==409
    assert client.request('DELETE','/api/assets/dashboard/board',json={'revision':5}).status_code==200
    assert client.get('/api/dashboards').json()==[]
    assert client.put('/api/dashboards/board',json={'name':'Overwrite','widgets':[],'revision':5}).status_code==410
    assert client.post('/api/assets/dashboard/board/restore').status_code==200
    assert client.get('/api/dashboards').json()[0]['name']=='V2'
    assert client.request('DELETE','/api/assets/dashboard/board',json={'revision':5}).status_code==200
    with accounts.connection(write=True) as conn:assets.execute(conn,'UPDATE prism_asset_trash SET deleted_at=?',((activity.now()-timedelta(days=2)).isoformat(),))
    assert assets.collect()['deleted']==['board']
    assert client.post('/api/assets/dashboard/board/restore').status_code==404
    assert client.get('/api/assets/dashboard/board/history').status_code==404

def test_dataset_delete_reference_protection_and_recovery(client):
    with storage.connect() as conn:
        conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',('data','source',activity.stamp(),b'',json.dumps({'kind':'file','path':'/not-opened'}),json.dumps({'rows':1,'columns':[]})))
    board=assets.save_local('board','Board',[{'datasetId':'data'}],None)
    assert client.request('DELETE','/api/assets/dataset/data',json={}).status_code==409
    assets.save_local('board','Board',[],board['revision'])
    # Retained chart history still protects the source.
    assert client.request('DELETE','/api/assets/dataset/data',json={}).status_code==409
    with accounts.connection(write=True) as conn:assets.execute(conn,"DELETE FROM prism_asset_versions WHERE kind='dashboard'")
    assert client.patch('/api/assets/dataset/data',json={'name':'new name','expected_name':'source'}).status_code==200
    assert client.request('DELETE','/api/assets/dataset/data',json={}).status_code==200
    assert client.get('/api/datasets/data').status_code==410
    assert client.post('/api/assets/dataset/data/restore').status_code==200
    assert client.get('/api/datasets/data').json()['name']=='new name'
