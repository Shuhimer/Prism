from ..support.connectors import configure_connectors
import io
import json
import os
import pyarrow as pa
import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app import storage,connectors
from app.main import app
from app.cluster.context import scope

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'sources.sqlite3')
    configure_connectors(monkeypatch, {'warehouse':{'kind':'postgres','dsn_env':'PRISM_TEST_SQL_DSN','tables':['public.facts']},'lake':{'kind':'s3','bucket':'safe-data','prefix':'team-a/'}})
    with TestClient(app) as value:yield value

def test_catalog_hides_credentials_and_rejects_unlisted_tables(client):
    result=client.get('/api/connectors')
    assert result.status_code==200
    assert [{k:v for k,v in item.items() if k!='capabilities'} for item in result.json()]==[{'name':'warehouse','kind':'postgres','revision':0,'tables':['public.facts']},{'name':'lake','kind':'s3','revision':0}]
    assert result.json()[0]['capabilities']['refresh']=='full_extract'
    assert result.json()[0]['capabilities']['remote_deployment_verified'] is False
    assert 'dsn' not in result.text and 'bucket' not in result.text
    assert client.post('/api/connectors/postgres',json={'connection':'warehouse','table':'public.secret','name':'x'}).status_code==403
    assert client.post('/api/connectors/postgres',json={'connection':'missing','table':'public.facts','name':'x'}).status_code==422

def test_workspace_scope(client,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    with scope('alice','workspace-a'):
        assert connectors.catalog()==[]
        with pytest.raises(HTTPException) as error:connectors.source('warehouse','postgres')
        assert error.value.status_code==403
    monkeypatch.delenv('DATA_VIZ_MODE')

def test_s3_path_scope_and_immutable_download(client,monkeypatch):
    payload=b'key,value\na,1\nb,2\n'
    class Body(io.BytesIO):pass
    class S3:
        def close(self): pass
        def head_object(self,**kw):
            assert kw=={'Bucket':'safe-data','Key':'team-a/facts.csv'}
            return {'ContentLength':len(payload),'ETag':'"abc"'}
        def get_object(self,**kw):
            assert kw=={'Bucket':'safe-data','Key':'team-a/facts.csv','IfMatch':'"abc"'}
            return {'Body':Body(payload)}
    from app import s3_connector
    monkeypatch.setattr(s3_connector.boto3,'client',lambda *args,**kwargs:S3())
    result=connectors.import_s3({'connection':'lake','key':'facts.csv','name':'External facts'})
    assert result['rows']==2
    assert client.get(f'/api/datasets/{result["id"]}').json()['rows']==2
    with pytest.raises(HTTPException):connectors.import_s3({'connection':'lake','key':'../secret.csv','name':'x'})

def test_postgres_arrow_types_and_numeric_decimal():
    from datetime import date,datetime,timezone
    from decimal import Decimal
    class Col:
        def __init__(self,name,oid):self.name=name;self.type_code=oid
    columns=[Col('id',20),Col('price',1700),Col('day',1082),Col('instant',1184)]
    schema=connectors.pg_schema(columns)
    row=connectors.pg_record((1,Decimal('12.5'),date(2025,1,1),datetime(2025,1,1,tzinfo=timezone.utc)),columns)
    assert pa.Table.from_pylist([row],schema=schema).num_rows==1
    with pytest.raises(HTTPException):connectors.pg_schema([Col('nested',3802)])

def test_sql_connector_streams_bounded_batches_into_dataset(client,monkeypatch):
    class Col:
        def __init__(self,name,oid):self.name=name;self.type_code=oid
    columns=[Col('id',20),Col('value',701)]
    class Cursor:
        description=columns
        def __init__(self,named):self.named=named;self.index=0
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def execute(self,query):
            text=str(query)
            assert 'public' in text and 'facts' in text
        def fetchmany(self,n):
            assert n<=8192
            if self.index: return []
            self.index+=1;return [(1,1.5),(2,2.5)]
    class Transaction:
        def __enter__(self):pass
        def __exit__(self,*args):pass
    class Connection:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def transaction(self):return Transaction()
        def execute(self,*args):pass
        def cursor(self,name=None):return Cursor(bool(name))
    monkeypatch.setenv('PRISM_TEST_SQL_DSN','not-shown')
    monkeypatch.setattr(connectors.psycopg,'connect',lambda dsn,connect_timeout:Connection())
    result=connectors.import_postgres({'connection':'warehouse','table':'public.facts','name':'SQL facts'})
    assert result['rows']==2
    assert client.get(f'/api/datasets/{result["id"]}').json()['rows']==2

@pytest.mark.parametrize('kind,url',[
    ('mysql','mysql+pymysql://user:password@localhost/db'),
    ('mariadb','mysql+pymysql://user:password@localhost/db'),
    ('oracle','oracle+oracledb://user:password@localhost:1521/?service_name=demo'),
    ('sqlserver','mssql+pyodbc://user:password@localhost/db?driver=FreeTDS'),
    ('sqlite','sqlite:///file:/tmp/demo?mode=ro&uri=true'),
    ('duckdb','duckdb:////tmp/demo.duckdb'),
    ('clickhouse','clickhousedb://user:password@localhost/db'),
    ('trino','trino://user@localhost:8080/db/schema'),
    ('snowflake','snowflake://user:password@account/db/schema'),
])
def test_dialect_driver_initializes_without_connecting(kind,url):
    from sqlalchemy import create_engine
    assert url.startswith(connectors.DIALECTS[kind]+'://')
    from app.features.connections.drivers import driver_available
    if not driver_available(kind):
        assert kind == 'trino'
        from app.features.connections.drivers import connection_args
        with pytest.raises(HTTPException) as exc:
            connection_args(kind, 60)
        assert exc.value.status_code == 503
        return
    engine=create_engine(url)
    engine.dispose()

@pytest.mark.parametrize('kind', ['sqlite','duckdb'])
def test_sqlite_and_duckdb_real_snapshot(tmp_path,monkeypatch,client,kind):
    from sqlalchemy import create_engine,text
    source=tmp_path/(kind+'.db')
    uri=('sqlite:///'+str(source)) if kind=='sqlite' else ('duckdb:///'+str(source))
    engine=create_engine(uri)
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE facts (id INTEGER, value FLOAT, label VARCHAR(20))'))
        conn.execute(text("INSERT INTO facts VALUES (1, 3.5, 'a'), (2, 5.5, 'b')"))
    engine.dispose()
    if kind=='sqlite':uri='sqlite:///file:'+str(source)+'?mode=ro&uri=true'
    monkeypatch.setenv('PRISM_TEST_SOURCE_DSN',uri)
    configure_connectors(monkeypatch, {'source':{'kind':kind,'dsn_env':'PRISM_TEST_SOURCE_DSN','tables':['main.facts']}})
    result=connectors.import_relational({'connection':'source','table':'main.facts','name':'facts'})
    assert result['rows']==2
    assert client.get(f'/api/datasets/{result["id"]}').json()['rows']==2


def test_timeout_validation_and_jdbc_catalog(client,monkeypatch):
    configure_connectors(monkeypatch, {'driver':{'kind':'jdbc','driver_class':'org.example.Driver','jar':'driver.jar','jdbc_url_env':'PRISM_URL','username_env':'PRISM_USER','password_env':'PRISM_PASSWORD','tables':['analytics.events']}})
    assert [{k:v for k,v in item.items() if k!='capabilities'} for item in client.get('/api/connectors').json()]==[{'name':'driver','kind':'jdbc','revision':0,'tables':['analytics.events']}]
    assert client.post('/api/connectors/jdbc',json={'connection':'driver','table':'analytics.private','name':'x'}).status_code==403
    assert client.post('/api/connectors/jdbc',json={'connection':'driver','table':'analytics.events','name':'x','timeout_seconds':0}).status_code==422
    assert connectors.SqlImport(connection='driver',table='analytics.events',name='x').timeout_seconds==60


def test_https_object_allowlist_and_timeout(client,monkeypatch):
    from contextlib import contextmanager
    payload=b'key,value\na,1\nb,2\n'
    @contextmanager
    def response():
        class Result:
            status_code=200
            def iter_content(self,size):return iter([payload])
        yield Result()
    def get(method,url,stream,timeout):
        assert url=='https://data.example/exports/curated/facts.csv'
        assert (stream,timeout)==(True,17)
        return response()
    from app import net_safety
    monkeypatch.setattr(net_safety,'safe_request',get)
    configure_connectors(monkeypatch, {'web':{'kind':'https','base_url':'https://data.example/exports','prefix':'curated/'}})
    result=connectors.import_object({'connection':'web','key':'facts.csv','name':'HTTPS facts','timeout_seconds':17})
    assert result['rows']==2
    with pytest.raises(HTTPException):connectors.import_object({'connection':'web','key':'../private.csv','name':'x'})
    with pytest.raises(HTTPException):connectors.import_object({'connection':'web','key':'%2e%2e/private.csv','name':'x'})


def test_all_connector_kinds_are_catalogued_without_secret_fields(client,monkeypatch):
    kinds=['postgres','mysql','mariadb','oracle','sqlserver','sqlite','duckdb','clickhouse','trino','snowflake','jdbc','s3','gcs','azure','https','sftp']
    configure_connectors(monkeypatch, {kind:{'kind':kind,'dsn_env':'PRISM_SECRET','tables':['public.facts'],'bucket':'private'} for kind in kinds})
    result=client.get('/api/connectors')
    assert result.status_code==200
    assert {item['kind'] for item in result.json()}==set(kinds)
    assert 'private' not in result.text and 'PRISM_SECRET' not in result.text

@pytest.mark.parametrize('kind,function',[
    ('connector_sql','import_relational'),('connector_object','import_object'),('connector_jdbc','import_jdbc'),
])
def test_cluster_dispatch_routes_new_connectors_without_credentials(kind,function,monkeypatch):
    from app.cluster import operations,repository
    assert kind in repository.KINDS
    received=[]
    monkeypatch.setattr(connectors,function,lambda spec:received.append(spec) or {'id':'dataset-123'})
    result=operations.execute(kind,{'spec':{'connection':'allowed','name':'facts','timeout_seconds':60}})
    assert result=={'dataset_id':'dataset-123'}
    assert received[0]['timeout_seconds']==60


def test_jdbc_driver_startup_checks_content_hash(tmp_path,monkeypatch):
    import hashlib
    from app.cluster import jdbc_drivers
    payload=b'example JDBC JAR bytes'
    expected=hashlib.sha256(payload).hexdigest()
    class Bucket:
        def head_object(self,**kwargs):return {'ContentLength':len(payload)}
        def get_object(self,**kwargs):return {'Body':io.BytesIO(payload)}
    monkeypatch.setattr(jdbc_drivers.boto3,'client',lambda *args,**kwargs:Bucket())
    monkeypatch.setenv('PRISM_S3_BUCKET','drivers')
    monkeypatch.setenv('PRISM_JDBC_DRIVER_DIR',str(tmp_path))
    monkeypatch.setenv('PRISM_JDBC_DRIVER_OBJECTS',json.dumps([{'key':'approved/test.jar','sha256':expected}]))
    jdbc_drivers.prepare()
    assert (tmp_path/'test.jar').read_bytes()==payload
    monkeypatch.setenv('PRISM_JDBC_DRIVER_OBJECTS',json.dumps([{'key':'approved/test.jar','sha256':'0'*64}]))
    with pytest.raises(RuntimeError):jdbc_drivers.prepare()


def test_optional_trino_driver_status_is_visible_before_execution(monkeypatch):
    import importlib.util
    from app.features.connections.drivers import connection_args
    from app.features.connections.schemas import catalog

    monkeypatch.setattr(importlib.util, 'find_spec', lambda name: None)
    available = {row['kind']: row['driver_available'] for row in catalog()}
    assert available['postgres'] and not available['trino']
    with pytest.raises(HTTPException, match='Trino') as error:
        connection_args('trino', 60)
    assert error.value.status_code == 503


def test_optional_trino_driver_does_not_require_orjson(monkeypatch):
    import importlib.util
    from app.features.connections.drivers import connection_args

    monkeypatch.setattr(importlib.util, 'find_spec', lambda name: object() if name == 'trino' else None)
    assert connection_args('trino', 73) == {'request_timeout': 73}


def test_optional_trino_sqlalchemy_decodes_result_without_external_server(monkeypatch):
    pytest.importorskip('trino')
    from requests import Response, Session
    from sqlalchemy import create_engine
    from app.features.connections.drivers import connection_args

    queries = []

    def send(session, request, **kwargs):
        assert request.url == 'http://localhost:8080/v1/statement'
        queries.append(request.body.decode())
        response = Response()
        response.status_code = 200
        response.headers['Content-Type'] = 'application/json'
        response._content = json.dumps({
            'id': 'test-query', 'infoUri': 'http://localhost:8080/query/test-query',
            'stats': {'state': 'FINISHED'}, 'warnings': [],
            'columns': [{'name': 'n', 'type': 'bigint',
                         'typeSignature': {'rawType': 'bigint', 'arguments': []}}],
            'data': [[42]],
        }).encode()
        return response

    monkeypatch.setattr(Session, 'send', send)
    engine = create_engine('trino://qa@localhost:8080/memory/qa',
                           connect_args=connection_args('trino', 60))
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql('SELECT 42 AS n').scalar_one() == 42
        assert queries == ['SELECT 42 AS n']
    finally:
        engine.dispose()
