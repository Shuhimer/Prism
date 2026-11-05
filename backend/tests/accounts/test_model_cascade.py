"""Model references participate in confirmed dataset deletion without bypassing jobs."""
import json
import pytest
from fastapi.testclient import TestClient
from app import storage,assets,activity,models
from app.main import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    with TestClient(app) as client:yield client

def seed():
    with storage.connect() as conn:
        for identifier,lineage in [('source',{}),('snapshot',{'source_dataset_id':'source'}),('output',{'source_dataset_id':'source','source_snapshot_dataset_id':'snapshot'}),('other',{})]:
            definition={'kind':'file','path':'/not-opened','lineage':lineage}
            conn.execute('INSERT INTO datasets(id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',(identifier,identifier,activity.stamp(),b'',json.dumps(definition),json.dumps({'rows':1,'columns':[]})))
    with models.local_conn() as conn:
        for identifier,artifact in [('trained',{'source_dataset_id':'source','source_snapshot_dataset_id':'snapshot','output_dataset_id':'output'}),('keep',{'source_dataset_id':'other'})]:
            conn.execute('INSERT INTO models(id,name,artifact,digest,signature) VALUES (?,?,?,?,?)',(identifier,identifier,json.dumps(artifact),'digest','signature'))
    assets.save_local('board','Board',[{'id':'out','datasetId':'output'},{'id':'keep','datasetId':'other'}],None)

def preview(client,target='snapshot'):
    response=client.get(f'/api/assets/dataset/{target}/deletion-preview?cascade=true');assert response.status_code==200,response.text
    return response.json()

def delete(client,p,target='snapshot'):
    return client.request('DELETE',f'/api/assets/dataset/{target}',json={'cascade_descendants':True,'reference_token':p['token']})

def ids():
    with models.local_conn() as conn:return [r[0] for r in conn.execute('SELECT id FROM models ORDER BY id')]

def test_snapshot_cascade_removes_model_and_output_keeps_upstream(client):
    seed();p=preview(client)
    assert not p['blocked'] and p['models']==[{'id':'trained','name':'trained'}]
    assert [r['id'] for r in p['downstream']]==['output']
    result=delete(client,p);assert result.status_code==200,result.text
    assert set(result.json()['deleted_ids'])=={'snapshot','output'}
    assert ids()==['keep']
    with storage.connect() as conn:assert not assets.hidden(conn,'dataset','source')
    assert [w['id'] for w in client.get('/api/dashboards').json()[0]['widgets']]==['keep']
    assert client.post('/api/assets/dataset/snapshot/restore').status_code==200
    assert ids()==['keep'] # Explicit permanent model removal is not undone by dataset restore.

def test_plain_deletion_retains_model_protection(client):
    seed();assert client.request('DELETE','/api/assets/dataset/snapshot',json={}).status_code==409
    assert ids()==['keep','trained']

def test_model_change_invalidates_confirmation(client):
    seed();p=preview(client)
    with models.local_conn() as conn:conn.execute("UPDATE models SET digest='changed' WHERE id='trained'")
    assert delete(client,p).status_code==409 and ids()==['keep','trained']

@pytest.mark.parametrize('model_id,blocked',[('trained',True),('keep',False),(None,True)])
def test_prediction_on_another_dataset_still_protects_its_model(client,model_id,blocked):
    seed()
    with storage.connect() as conn:
        conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',('job','predict','running',activity.stamp(),activity.stamp(),None,None))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',('job',json.dumps({'identifier':'other',**({'model_id':model_id} if model_id else {})})))
    p=preview(client);assert p['blocked']==blocked
    result=delete(client,p);assert result.status_code==(409 if blocked else 200),result.text
    if blocked:assert ids()==['keep','trained']

def test_model_removal_rolls_back_with_dataset_failure(client,monkeypatch):
    seed();p=preview(client)
    original=assets.snapshot
    def fail(conn,kind,identifier,content):
        if identifier=='snapshot':raise __import__('fastapi').HTTPException(409,'forced failure')
        return original(conn,kind,identifier,content)
    monkeypatch.setattr(assets,'snapshot',fail)
    assert delete(client,p).status_code==409
    assert ids()==['keep','trained']
    assert len(client.get('/api/dashboards').json()[0]['widgets'])==2
    with storage.connect() as conn:assert not assets.hidden(conn,'dataset','output')

def test_real_training_snapshot_cascade_and_late_model_publication(client):
    import pandas as pd
    from app.analysis import AnalysisConfig
    from fastapi import HTTPException
    source=storage.save('Training input',pd.DataFrame({'x':range(12),'y':[2*x+1 for x in range(12)]}))
    result=models.train(source['id'],AnalysisConfig(method='regression',features=['x'],target='y'))
    artifact=models.get(result['model_id'])['artifact']
    target=result['source_snapshot_dataset_id'];p=preview(client,target)
    assert [m['id'] for m in p['models']]==[result['model_id']]
    assert delete(client,p,target).status_code==200
    assert storage.get(source['id'])['rows']==12
    assert ids()==[]
    with pytest.raises(HTTPException) as caught:models.save_artifact('late-model','Late publication',artifact)
    assert caught.value.status_code==409
    assert ids()==[]
