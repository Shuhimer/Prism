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


def seed_detach():
    with storage.connect() as conn:
        conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',('data','source',activity.stamp(),b'',json.dumps({'kind':'file','path':'/not-opened'}),json.dumps({'rows':1,'columns':[]})))
    linked={'id':'linked','datasetId':'data','config':{'title':'Linked'}}
    note={'id':'note','kind':'text','content':'Keep me'}
    old=assets.save_local('board','Board',[linked,note],None)
    assets.save_local('board','Board',[linked,note],old['revision'])


def test_detach_preview_delete_preserves_unrelated_widgets_and_history(client):
    seed_detach()
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert preview['boards']==[{'id':'board','name':'Board','widgets':1}]
    assert preview['history_count']==1 and not preview['blocked']
    result=client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']})
    assert result.status_code==200,result.text
    board=client.get('/api/dashboards').json()[0]
    assert board['revision']==3 and [w['id'] for w in board['widgets']]==['note']
    with accounts.connection() as conn:
        history=assets.execute(conn,"SELECT content FROM prism_asset_versions WHERE kind='dashboard'").fetchall()
        assert len(history)==1
        assert [w['id'] for w in json.loads(history[0]['content'])['widgets']]==['note']
    assert client.post('/api/assets/dataset/data/restore').status_code==200
    assert len(client.get('/api/dashboards').json()[0]['widgets'])==1


def test_detach_requires_fresh_confirmation_and_rolls_back(client):
    seed_detach()
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assets.save_local('board','Changed',[{'datasetId':'data'}],2)
    result=client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']})
    assert result.status_code==409
    assert client.get('/api/datasets/data').status_code==200
    assert client.get('/api/dashboards').json()[0]['widgets']==[{'datasetId':'data'}]
    assert client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True}).status_code==409


@pytest.mark.parametrize('blocker',['derived','job'])
def test_detach_allows_confirmed_source_trash_but_blocks_running_jobs(client,blocker):
    seed_detach()
    with storage.connect() as conn:
        if blocker=='derived':
            conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',('derived','Derived',activity.stamp(),b'',json.dumps({'kind':'pivot','source_id':'data'}),'{}'))
        else:
            conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',('active','analysis','running',activity.stamp(),activity.stamp(),None,None))
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert preview['blocked'] == (blocker=='job')
    response=client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']})
    assert response.status_code==(409 if blocker=='job' else 200)
    assert len(client.get('/api/dashboards').json()[0]['widgets'])==(2 if blocker=='job' else 1)
    if blocker=='derived':
        with accounts.connection(write=True) as conn:assets.execute(conn,'UPDATE prism_asset_trash SET deleted_at=?',((activity.now()-timedelta(days=3651)).isoformat(),))
        assert 'data' in assets.collect()['blocked']
        assert client.post('/api/assets/dataset/data/restore').status_code==200


def test_history_only_reference_can_be_detached(client):
    seed_detach()
    assets.save_local('board','Board',[],2)
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert preview['boards']==[] and preview['history_count']==2
    assert client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']}).status_code==200


def test_directional_lineage_lists_downstream_not_output_mentions(client):
    seed_detach()
    with storage.connect() as conn:
        for identifier,definition in [('child',{'kind':'pivot','source_id':'data'}),('grandchild',{'kind':'join','left_id':'child','right_id':'other'}),('parent',{'kind':'file','target_id':'data','outputs':['data'],'description':'data'})]:
            conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',(identifier,identifier.title(),activity.stamp(),b'',json.dumps(definition),'{}'))
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert preview['downstream']==[{'id':'child','name':'Child','direct':True,'retained_history':False},{'id':'grandchild','name':'Grandchild','direct':False,'retained_history':False}]
    target=client.get('/api/assets/dataset/grandchild/deletion-preview').json()
    assert target['downstream']==[] and not target['blocked']
    assert {row['id'] for row in target['upstream']}=={'child','other'}
    assert client.request('DELETE','/api/assets/dataset/grandchild',json={}).status_code==200


def test_output_mentions_in_parent_history_do_not_block_target_delete(client):
    seed_detach()
    with accounts.connection(write=True) as conn:
        assets.snapshot(conn,'dataset','parent',{'name':'Parent','definition':{'kind':'file','output_id':'data'}})
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert not preview['blocked']
    assert client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']}).status_code==200


def test_source_trash_blocks_join_until_restore_and_target_deletion_keeps_parents(client):
    import pandas as pd
    from app import relational
    from app.query_models import JoinSpec,JoinKey
    left=storage.save('Left',pd.DataFrame({'key':[1,2],'value':[10,20]}))
    right=storage.save('Right',pd.DataFrame({'key':[1,2],'label':['a','b']}))
    joined=relational.create_join(JoinSpec(left_id=left['id'],right_id=right['id'],keys=[JoinKey(left='key',right='key')]))
    source=left['id'];target=joined['id']
    preview=client.get(f'/api/assets/dataset/{source}/deletion-preview').json()
    assert any(d['id']==target for d in preview['downstream'])
    assert client.request('DELETE',f'/api/assets/dataset/{source}',json={'detach_references':True,'reference_token':preview['token']}).status_code==200
    assert client.get(f'/api/datasets/{target}').status_code==410
    assert client.post(f'/api/assets/dataset/{source}/restore').status_code==200
    assert client.get(f'/api/datasets/{target}').status_code==200
    assert client.request('DELETE',f'/api/assets/dataset/{target}',json={}).status_code==200
    assert client.get(f'/api/datasets/{source}').status_code==200
    assert client.get(f'/api/datasets/{right["id"]}').status_code==200


def test_detach_failure_after_board_update_rolls_back_everything(client):
    seed_detach()
    with accounts.connection(write=True) as conn:
        assets.snapshot(conn,'dashboard','board',{'name':'Legacy','widgets':[],'legacy_reference':'data'})
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']}).status_code==409
    board=client.get('/api/dashboards').json()[0]
    assert board['revision']==2 and len(board['widgets'])==2
    assert client.get('/api/datasets/data').status_code==200


def test_detach_permission_denial_exposes_no_board_names(client,monkeypatch):
    from fastapi import HTTPException
    seed_detach()
    def denied(*args,**kwargs):raise HTTPException(403,'Denied')
    monkeypatch.setattr(assets,'board',denied)
    preview=client.get('/api/assets/dataset/data/deletion-preview').json()
    assert preview['permission_blocked'] and preview['boards']==[]
    assert client.request('DELETE','/api/assets/dataset/data',json={'detach_references':True,'reference_token':preview['token']}).status_code==409


def test_cascade_deletes_entire_descendant_tree_and_its_widgets(client):
    seed_detach()
    with storage.connect() as conn:
        for identifier,definition in [('child',{'kind':'join','left_id':'data','right_id':'other'}),('grandchild',{'source_id':'child'}),('other',{'kind':'file'}),('unrelated',{'kind':'file'})]:
            conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',(identifier,identifier,activity.stamp(),b'',json.dumps(definition),json.dumps({'rows':1,'columns':[]})))
    assets.save_local('children','Child charts',[{'id':'c','datasetId':'grandchild','config':{}},{'id':'keep','datasetId':'unrelated','config':{}}],None)
    preview=client.get('/api/assets/dataset/data/deletion-preview?cascade=true').json()
    assert set(preview['targets'])=={'data','child','grandchild'}
    assert {b['id'] for b in preview['boards']}=={'board','children'}
    response=client.request('DELETE','/api/assets/dataset/data',json={'cascade_descendants':True,'reference_token':preview['token']})
    assert response.status_code==200,response.text
    assert set(response.json()['deleted_ids'])=={'data','child','grandchild'}
    trashed={r['asset_id'] for r in client.get('/api/assets/trash').json()}
    assert trashed=={'data','child','grandchild'}
    assert next(b for b in client.get('/api/dashboards').json() if b['id']=='children')['widgets'][0]['id']=='keep'
    # Restoring just the source does not silently resurrect descendants.
    assert client.post('/api/assets/dataset/data/restore').status_code==200
    assert client.get('/api/datasets/child').status_code==410


def test_cascade_preview_is_invalidated_by_new_descendant(client):
    seed_detach()
    preview=client.get('/api/assets/dataset/data/deletion-preview?cascade=true').json()
    with storage.connect() as conn:
        conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',('new-child','new-child',activity.stamp(),b'',json.dumps({'source_id':'data'}),json.dumps({'rows':1,'columns':[]})))
    response=client.request('DELETE','/api/assets/dataset/data',json={'cascade_descendants':True,'reference_token':preview['token']})
    assert response.status_code==409
    assert client.get('/api/assets/trash').json()==[]
    assert len(client.get('/api/dashboards').json()[0]['widgets'])==2


def test_cascade_uses_historical_transitive_edges_and_rolls_back(client,monkeypatch):
    seed_detach()
    with storage.connect() as conn:
        for identifier,definition in [('child',{'source_id':'data'}),('historical-grandchild',{'kind':'file'})]:
            conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',(identifier,identifier,activity.stamp(),b'',json.dumps(definition),json.dumps({'rows':1,'columns':[]})))
    with accounts.connection(write=True) as conn:
        assets.snapshot(conn,'dataset','historical-grandchild',{'name':'old','definition':{'source_id':'child'}})
    preview=client.get('/api/assets/dataset/data/deletion-preview?cascade=true').json()
    assert set(preview['targets'])=={'data','child','historical-grandchild'}
    original=assets.snapshot
    def fail(conn,kind,identifier,content):
        if identifier=='historical-grandchild':
            from fastapi import HTTPException
            raise HTTPException(409,'Simulated failure')
        return original(conn,kind,identifier,content)
    monkeypatch.setattr(assets,'snapshot',fail)
    response=client.request('DELETE','/api/assets/dataset/data',json={'cascade_descendants':True,'reference_token':preview['token']})
    assert response.status_code==409
    assert client.get('/api/assets/trash').json()==[]
    assert len(client.get('/api/dashboards').json()[0]['widgets'])==2


@pytest.mark.parametrize('scope,blocked,reason',[('data',True,'active_job'),('other',False,None),(None,True,'unscoped_active_job')])
def test_deletion_blocks_only_related_or_unscoped_jobs(client,scope,blocked,reason):
    seed_detach()
    with storage.connect() as conn:
        conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',('running','analysis','running',activity.stamp(),activity.stamp(),None,None))
        if scope:conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',('running',json.dumps({'identifier':scope,'_dataset_pins':{}})))
    preview=client.get('/api/assets/dataset/data/deletion-preview?cascade=true').json()
    assert preview['blocked']==blocked
    assert preview['blocking_reasons']==([reason] if reason else [])
    result=client.request('DELETE','/api/assets/dataset/data',json={'cascade_descendants':True,'reference_token':preview['token']})
    assert result.status_code==(409 if blocked else 200)


def test_agent_with_dynamic_tools_keeps_conservative_deletion_protection(client):
    seed_detach()
    with storage.connect() as conn:
        conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',('agent','agent_chat','running',activity.stamp(),activity.stamp(),None,None))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',('agent',json.dumps({'context':{'dataset_id':'other'}})))
    preview=client.get('/api/assets/dataset/data/deletion-preview?cascade=true').json()
    assert preview['blocked'] and preview['blocking_reasons']==['unscoped_active_job']


def test_trash_retention_advances_past_protected_batch_and_wraps(client):
    old=(activity.now()-timedelta(days=100)).isoformat()
    later=(activity.now()-timedelta(days=99)).isoformat()
    with accounts.connection(write=True) as conn:
        for identifier,definition in [('a',{}),('b',{}),('dependent',{'source_ids':['a','b']})]:
            conn.execute('INSERT INTO datasets (id,name,created_at,content,definition,profile_json) VALUES (?,?,?,?,?,?)',
                         (identifier,identifier,old,b'',json.dumps(definition),'{}'))
        for identifier in ['a','b']:
            conn.execute('INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',('local','dataset',identifier,identifier,old,'local'))
        conn.execute('INSERT INTO prism_local_dashboards VALUES (?,?,?,?,?,?,?)',('local','later','Later','[]',1,'local',later))
        conn.execute('INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',('local','dashboard','later','Later',later,'local'))
    first=assets.collect(limit=2)
    assert first=={'deleted':[],'blocked':['a','b']}
    assert assets.collect(limit=2)['deleted']==['later']
    with accounts.connection(write=True) as conn:
        conn.execute("DELETE FROM datasets WHERE id='dependent'")
    assert assets.collect(limit=2)['deleted']==['a','b']
    assert assets.collect(limit=2)=={'deleted':[],'blocked':[]}
