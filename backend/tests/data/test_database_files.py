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

def test_existing_uploaded_snapshot_cannot_be_replaced(client,tmp_path):
    path=database(tmp_path,'sqlite')
    payload={'alias':'snapshot','kind':'sqlite'}
    assert client.post('/api/admin/connections/files',data=payload,files={'file':(path.name,path.read_bytes())}).status_code==200
    original=json.loads(repository.get('snapshot')['settings'])['_database_file']
    response=client.post('/api/admin/connections/files',data={**payload,'revision':'1'},files={'file':(path.name,path.read_bytes())})
    assert response.status_code==409
    assert repository.get('snapshot')['revision']==1
    assert [p.name for p in files.folder().iterdir()]==[original['local_name']]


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
