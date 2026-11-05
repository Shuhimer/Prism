"""Real uploaded file databases and shared-object transport contracts."""
import json
import sqlite3
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import storage, connectors
from app.features.connections import files, repository
from app.main import app

from ..support.database_files import client,database

@pytest.mark.parametrize('kind',['sqlite','duckdb'])
def test_upload_discover_import_without_original_path(client,tmp_path,kind):
    path=database(tmp_path,kind)
    response=client.post('/api/admin/connections/files',data={'alias':'uploaded','kind':kind},files={'file':(path.name,path.read_bytes(),'application/octet-stream')})
    assert response.status_code==200,response.text
    row=response.json()
    assert row['settings']['tables']==['main.customers','main.sales']
    assert row['credential_fields']==[] and 'dsn' not in str(row)
    assert '_database_file' not in response.text and str(tmp_path) not in response.text
    path.unlink()
    result=connectors.import_relational({'connection':'uploaded','table':'main.sales','name':'Extracted'})
    assert result['rows']==2
    rejected=client.post('/api/admin/connections',json={'alias':'uploaded','kind':kind,'revision':1,'settings':{**row['settings'],'tables':['main.hidden_view']}})
    assert rejected.status_code==422
    descriptor=json.loads(repository.get('uploaded')['settings'])['_database_file']
    assert client.request('DELETE','/api/admin/connections/uploaded',json={'revision':1}).status_code==200
    assert not (files.folder()/descriptor['local_name']).exists()
    assert client.get('/api/datasets/'+result['id']).status_code==200

@pytest.mark.parametrize('kind',['sqlite','duckdb'])
def test_server_paths_cannot_be_registered(client,kind):
    response=client.post('/api/admin/connections',json={'alias':'unsafe','kind':kind,'settings':{'tables':['main.sales']},'secrets':{'dsn':kind+':////etc/private.db'}})
    assert response.status_code==422
    forged=client.post('/api/admin/connections',json={'alias':'unsafe','kind':kind,'settings':{'file_name':'private.db','tables':['main.sales'],'_database_file':{'local_name':'../../private.db'}}})
    assert forged.status_code==422


def test_invalid_and_oversized_uploads_leave_no_local_files(client,tmp_path,monkeypatch):
    response=client.post('/api/admin/connections/files',data={'alias':'broken','kind':'sqlite'},files={'file':('broken.db',b'not a database','application/octet-stream')})
    assert response.status_code==422
    assert list(files.folder().iterdir())==[]
    path=database(tmp_path,'sqlite');monkeypatch.setenv('DATA_VIZ_MAX_UPLOAD_BYTES','16')
    response=client.post('/api/admin/connections/files',data={'alias':'large','kind':'sqlite'},files={'file':(path.name,path.read_bytes(),'application/octet-stream')})
    assert response.status_code==413
    assert list(files.folder().iterdir())==[]


def test_shared_object_resolves_on_another_pod(client,tmp_path,monkeypatch):
    from app.cluster import blobs
    path=database(tmp_path,'sqlite');objects={}
    monkeypatch.setattr(files,'enabled',lambda:True)
    def put(source,category):
        assert category=='connections'
        data=Path(source).read_bytes();key=blobs.prefix()+'connections/test.sqlite';objects[key]=data
        return {'key':key,'size':len(data),'etag':'test'}
    monkeypatch.setattr(blobs,'put',put)
    response=client.post('/api/admin/connections/files',data={'alias':'shared_file','kind':'sqlite'},files={'file':(path.name,path.read_bytes(),'application/octet-stream')})
    assert response.status_code==200,response.text
    descriptor=json.loads(repository.get('shared_file')['settings'])['_database_file']
    assert 'object' in descriptor and 'local_name' not in descriptor
    assert list(files.folder().iterdir())==[]
    path.unlink()
    def local(item):
        target=tmp_path/'another-pod-cache.sqlite';target.write_bytes(objects[blobs.checked(item)]);return target
    monkeypatch.setattr(blobs,'local',local)
    result=connectors.import_relational({'connection':'shared_file','table':'main.sales','name':'From shared storage'})
    assert result['rows']==2


def test_uploaded_database_objects_participate_in_retention():
    from app.cluster.maintenance import eligible,object_keys
    key='workspaces/'+'a'*64+'/connections/database.duckdb'
    assert eligible(key)
    assert key in set(object_keys({'settings':json.dumps({'_database_file':{'object':{'key':key}}})}))

def test_existing_uploaded_snapshot_replaced_with_revision_guard(client,tmp_path):
    path=database(tmp_path,'sqlite')
    payload={'alias':'snapshot','kind':'sqlite'}
    assert client.post('/api/admin/connections/files',data=payload,files={'file':(path.name,path.read_bytes())}).status_code==200
    original=json.loads(repository.get('snapshot')['settings'])['_database_file']
    response=client.post('/api/admin/connections/files',data={**payload,'revision':'1'},files={'file':(path.name,path.read_bytes())})
    assert response.status_code==200
    assert repository.get('snapshot')['revision']==2
    assert (files.folder()/original['local_name']).exists()
    stale=client.post('/api/admin/connections/files',data={**payload,'revision':'1'},files={'file':(path.name,path.read_bytes())})
    assert stale.status_code==409
    assert len(list(files.folder().iterdir()))==2


def test_legacy_path_connection_can_be_upgraded_in_place(client,tmp_path):
    from app import accounts
    from app.cluster.context import identity
    accounts.me()
    with repository.connection(write=True) as conn:
        accounts.execute(conn,'INSERT INTO prism_connections VALUES (?,?,?,?,?,?,?,?,?)',(identity().workspace,'legacy','sqlite',json.dumps({'tables':['main.sales'],'_credential_fields':['dsn']}),'old-credential',1,60,1,accounts.now()))
    path=database(tmp_path,'sqlite')
    response=client.post('/api/admin/connections/files',data={'alias':'legacy','kind':'sqlite','revision':'1'},files={'file':(path.name,path.read_bytes())})
    assert response.status_code==200,response.text
    assert response.json()['revision']==2 and response.json()['credential_fields']==[]
    assert repository.get('legacy')['credential']==''


@pytest.mark.parametrize('kind',['sqlite','duckdb'])
def test_replacement_refreshes_multiple_managed_datasets(client,tmp_path,kind):
    import time
    from app import managed_sources as m,polars_engine
    from ..support.managed_sources import refresh
    path=database(tmp_path,kind)
    def upload(revision):
        return client.post('/api/admin/connections/files',data={'alias':'updating','kind':kind,'revision':str(revision)},files={'file':(path.name,path.read_bytes())})
    assert upload(0).status_code==200
    states=[m.create(m.Create(connection='updating',sql='SELECT * FROM main.sales',name=f'linked {i}')) for i in range(2)]
    for state in states:assert refresh(state['id'])['status']=='succeeded'
    old=[m.detail(state['id'])['current_version_id'] for state in states]
    conn=sqlite3.connect(path) if kind=='sqlite' else __import__('duckdb').connect(str(path))
    conn.execute('INSERT INTO sales VALUES(3,50.5)');conn.commit();conn.close()
    assert upload(1).status_code==200
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        m.tick()
        current=[m.detail(state['id']) for state in states]
        if all(row['current_version_id']!=version and row['status']=='succeeded' for row,version in zip(current,old)):break
        time.sleep(.05)
    assert all(row['current_version_id']!=version for row,version in zip(current,old))
    for row in current:assert polars_engine.source(row['id']).collect().height==3
    for version in old:assert polars_engine.source(version).collect().height==2
    # A missing previously allowed table cannot break existing registrations.
    conn=sqlite3.connect(path) if kind=='sqlite' else __import__('duckdb').connect(str(path))
    conn.execute('DROP TABLE customers');conn.commit();conn.close()
    assert upload(2).status_code==422
    assert repository.get('updating')['revision']==2


def test_local_retired_cleanup_preserves_current_and_grace_period(client,tmp_path):
    import os,time
    path=database(tmp_path,'sqlite');payload={'alias':'cleanup','kind':'sqlite'}
    assert client.post('/api/admin/connections/files',data=payload,files={'file':(path.name,path.read_bytes())}).status_code==200
    old=json.loads(repository.get('cleanup')['settings'])['_database_file']['local_name']
    assert client.post('/api/admin/connections/files',data={**payload,'revision':'1'},files={'file':(path.name,path.read_bytes())}).status_code==200
    files.cleanup_retired();assert (files.folder()/old).exists()
    ancient=time.time()-90000
    for item in files.folder().iterdir():os.utime(item,(ancient,ancient))
    files.cleanup_retired()
    assert not (files.folder()/old).exists()
    assert len(list(files.folder().iterdir()))==1


def test_changed_columns_keep_last_published_dataset(client,tmp_path):
    import time
    from app import managed_sources as m,polars_engine
    from ..support.managed_sources import refresh
    path=database(tmp_path,'sqlite');payload={'alias':'schema_guard','kind':'sqlite'}
    assert client.post('/api/admin/connections/files',data=payload,files={'file':(path.name,path.read_bytes())}).status_code==200
    state=m.create(m.Create(connection='schema_guard',sql='SELECT * FROM main.sales',name='stable schema'))
    assert refresh(state['id'])['status']=='succeeded'
    version=m.detail(state['id'])['current_version_id']
    with sqlite3.connect(path) as conn:conn.execute('ALTER TABLE sales ADD COLUMN extra TEXT')
    assert client.post('/api/admin/connections/files',data={**payload,'revision':'1'},files={'file':(path.name,path.read_bytes())}).status_code==200
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        m.tick();current=m.detail(state['id'])
        if current['status']=='failed':break
        time.sleep(.05)
    assert current['status']=='failed' and current['current_version_id']==version
    assert polars_engine.source(state['id']).collect().columns==['id','amount']
    m.tick();assert m.detail(state['id'])['status']=='failed' # no endless retry
