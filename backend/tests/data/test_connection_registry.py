import json
import sqlite3
import time
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import accounts, connectors, storage, managed_sources
from app.cluster.context import scope
from app.features.connections import repository as registry, probes
from app.features.connections.schemas import ConnectionSpec, catalog
from app.main import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.delenv('PRISM_CONNECTOR_ENCRYPTION_KEY',raising=False)
    monkeypatch.delenv('PRISM_AI_ENCRYPTION_KEY',raising=False)
    monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS','{}')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'workspace.sqlite3')
    with TestClient(app) as client:yield client

def spec(**patch):
    return {'alias':'sales','kind':'postgres','settings':{'tables':['public.orders']},'secrets':{'dsn':'postgresql://reader:super-secret@example.com/sales'},**patch}

def test_catalog_and_write_only_credentials(client):
    assert len(client.get('/api/admin/connections').json()['types'])==21
    result=client.post('/api/admin/connections',json=spec())
    assert result.status_code==200,result.text
    assert result.json()['credential_fields']==['dsn'] and result.json()['revision']==1
    assert 'super-secret' not in result.text
    row=registry.get('sales')
    assert 'super-secret' not in row['credential'] and 'super-secret' not in row['settings']
    assert registry.credential(connectors.source('sales','postgres'),'dsn').endswith('@example.com/sales')
    assert (storage.catalog_path().parent/'.connector-key').stat().st_mode & 0o777==0o600
    assert 'super-secret' not in client.get('/api/admin/audit').text
    assert 'dsn' not in client.get('/api/connectors').text
    update=spec(revision=1,secrets={},timeout_seconds=125)
    assert client.post('/api/admin/connections',json=update).status_code==200
    assert 'super-secret' in registry.decrypt(registry.get('sales'))['dsn']
    assert client.post('/api/admin/connections',json=update).status_code==409
    assert connectors.catalog()[0]['capabilities']['default_timeout_seconds']==125
    assert connectors.catalog()[0]['revision']==2
    assert 'secrets' not in connectors.catalog()[0]
    assert client.post('/api/admin/connections',json=spec(revision=2,enabled=False,secrets={})).status_code==200
    assert connectors.catalog()==[]
    assert client.post('/api/admin/connections/sales/test',json={'revision':3}).status_code==409

def test_workspace_and_permission_boundaries(client):
    client.post('/api/admin/connections',json=spec())
    with scope('alice','other'):
        assert registry.rows()==[]
        for fn in [lambda:registry.save(ConnectionSpec(**spec())),lambda:registry.remove('sales',1),lambda:probes.run({'alias':'sales','revision':1})]:
            with pytest.raises(HTTPException) as error:fn()
            assert error.value.status_code==403
    with scope('alice','default'):
        with pytest.raises(HTTPException):registry.save(ConnectionSpec(**spec()))

def test_environment_ignored_and_input_validation(client,monkeypatch):
    monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps({'sales':{'kind':'postgres','dsn_env':'PRISM_EXISTING_SECRET','tables':['public.orders']}}))
    assert client.get('/api/admin/connections').json()['connections']==[]
    assert client.get('/api/connectors').json()==[]
    assert client.post('/api/admin/connections',json=spec()).status_code==200
    assert client.get('/api/admin/connections').json()['connections'][0]['origin']=='managed'
    monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS','invalid JSON is ignored')
    assert client.get('/api/connectors').status_code==200
    for invalid in [spec(alias='invalid',settings={'dsn_env':'PRISM_AI_ENCRYPTION_KEY','tables':['x.y']}),spec(alias='invalid',settings={'tables':['orders']}),spec(alias='invalid',kind='mysql'),spec(alias='invalid',settings={'tables':['x.y'],'password':'secret'}),spec(timeout_seconds=0),spec(alias='../other')]:
        assert client.post('/api/admin/connections',json=invalid).status_code==422


def test_database_uri_placeholders_are_type_specific(client):
    from app.features.connections.schemas import SQL, URI_EXAMPLES
    forms={entry['kind']:entry for entry in client.get('/api/admin/connections').json()['types']}
    for kind,dialect in SQL.items():
        if kind in {'sqlite','duckdb'}:
            assert not any(field['key']=='dsn' for field in forms[kind]['fields'])
            assert next(field for field in forms[kind]['fields'] if field['key']=='file_name')['type']=='file'
            continue
        field=next(field for field in forms[kind]['fields'] if field['key']=='dsn')
        assert field['placeholder']==URI_EXAMPLES[kind]
        assert field['placeholder'].startswith(dialect+'://')
        assert 'value' not in field
    assert 'service_name=ORCLPDB1' in URI_EXAMPLES['oracle']
    assert 'driver=FreeTDS' in URI_EXAMPLES['sqlserver']
    assert 'warehouse=WH&role=ROLE' in URI_EXAMPLES['snowflake']
    assert 'sqlite' not in URI_EXAMPLES and 'duckdb' not in URI_EXAMPLES



def test_catalog_marks_real_optional_defaults(client):
    forms={entry['kind']:entry for entry in client.get('/api/admin/connections').json()['types']}
    defaults={(kind,field['key']):field['default_value'] for kind,entry in forms.items() for field in entry['fields'] if 'default_value' in field}
    assert defaults=={('sftp','port'):22,('sftp','root'):'/',('rest','max_pages'):10000}
    assert all(field['placeholder']==str(field['default_value']) for entry in forms.values() for field in entry['fields'] if 'default_value' in field)
    assert all(not field['required'] for entry in forms.values() for field in entry['fields'] if 'default_value' in field)
    assert ConnectionSpec(**spec()).timeout_seconds==60
    result=client.post('/api/admin/connections',json=spec())
    assert result.status_code==200,result.text
    assert result.json()['timeout_seconds']==60
    assert result.json()['settings']=={'tables':['public.orders']}



@pytest.mark.parametrize(('kind','key','override','default','settings','secrets'),[
    ('rest','max_pages',3,10000,{'tables':['orders'],'resources':{'orders':'/orders'},'base_url':'https://api.example.com'},{}),
    ('sftp','port',2222,22,{'host':'sftp.example.com','username':'reader','known_hosts_path':'/etc/ssh/known_hosts'},{'password':'secret'}),
    ('sftp','root','/reports','/',{'host':'sftp.example.com','username':'reader','known_hosts_path':'/etc/ssh/known_hosts'},{'password':'secret'}),
])
def test_clearing_optional_setting_restores_runtime_default(client,kind,key,override,default,settings,secrets):
    value={'alias':'source','kind':kind,'settings':{**settings,key:override},'secrets':secrets}
    response=client.post('/api/admin/connections',json=value)
    assert response.status_code==200,response.text
    assert registry.runtime_entries()['source'][key]==override
    response=client.post('/api/admin/connections',json={**value,'settings':settings,'secrets':{},'revision':1})
    assert response.status_code==200,response.text
    assert key not in response.json()['settings']
    assert registry.runtime_entries()['source'].get(key,default)==default


def test_sqlite_probe_job_import_and_delete(client,tmp_path):
    path=tmp_path/'source.db'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE facts(id INTEGER,value REAL)');conn.execute('INSERT INTO facts VALUES(1,2.5)')
    result=client.post('/api/admin/connections/files',data={'alias':'sales','kind':'sqlite'},files={'file':('source.sqlite',path.read_bytes(),'application/octet-stream')})
    path.unlink()  # Import succeeds from the service-owned copy.
    assert result.status_code==200,result.text
    response=client.post('/api/admin/connections/sales/test',json={'revision':1})
    assert response.status_code==202,response.text
    for _ in range(100):
        job=client.get('/api/jobs/'+response.json()['id']).json()
        if job['status'] in {'succeeded','failed'}:break
        time.sleep(.01)
    assert job['status']=='succeeded',job
    assert job['result']['value']['ok']
    output=connectors.import_relational({'connection':'sales','table':'main.facts','name':'Imported'})
    assert output['rows']==1
    deleted=client.request('DELETE','/api/admin/connections/sales',json={'revision':1})
    assert deleted.status_code==200,deleted.text
    assert client.get('/api/datasets/'+output['id']).status_code==200

def test_probe_redacts_driver_errors_and_checks_revision(client,monkeypatch):
    client.post('/api/admin/connections',json=spec())
    def fail(*args):raise RuntimeError('postgresql://reader:super-secret@host')
    monkeypatch.setattr(probes,'probe',fail)
    with pytest.raises(HTTPException) as error:probes.run({'alias':'sales','revision':1})
    assert 'super-secret' not in error.value.detail
    with pytest.raises(HTTPException) as error:probes.run({'alias':'sales','revision':2})
    assert error.value.status_code==409

def test_disabled_connection_with_source_cannot_be_deleted(client):
    client.post('/api/admin/connections',json=spec())
    managed_sources.create(managed_sources.Create(connection='sales',table='public.orders',name='Online'))
    client.post('/api/admin/connections',json=spec(revision=1,secrets={},enabled=False))
    response=client.request('DELETE','/api/admin/connections/sales',json={'revision':2})
    assert response.status_code==409,response.text

def test_s3_credentials_do_not_mutate_environment(client,monkeypatch):
    monkeypatch.setenv('AWS_ACCESS_KEY_ID','original')
    client.post('/api/admin/connections',json=spec(kind='s3',settings={'bucket':'safe','prefix':'team/'},secrets={'access_key_id':'managed-key','secret_access_key':'managed-secret'}))
    assert registry.aws_credentials(connectors.source('sales','s3'))=={'aws_access_key_id':'managed-key','aws_secret_access_key':'managed-secret'}
    import os
    assert os.environ['AWS_ACCESS_KEY_ID']=='original'

def test_cluster_requires_valid_shared_key(client,monkeypatch):
    monkeypatch.setattr(registry,'enabled',lambda:True)
    assert not registry.encryption_ready()
    with pytest.raises(HTTPException):registry.cipher()
    from cryptography.fernet import Fernet
    monkeypatch.setenv('PRISM_CONNECTOR_ENCRYPTION_KEY',Fernet.generate_key().decode())
    assert registry.encryption_ready()
    assert len(catalog())==21

def test_lost_local_key_is_not_silently_replaced(client):
    assert client.post('/api/admin/connections',json=spec()).status_code==200
    key=storage.catalog_path().parent/'.connector-key'
    original=key.read_bytes();key.unlink()
    with pytest.raises(HTTPException) as error:registry.decrypt(registry.get('sales'))
    assert error.value.status_code==503 and not key.exists()
    key.write_bytes(original)
    assert 'super-secret' in registry.decrypt(registry.get('sales'))['dsn']
