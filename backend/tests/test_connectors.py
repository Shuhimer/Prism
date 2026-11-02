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
    monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps({'warehouse':{'kind':'postgres','dsn_env':'PRISM_TEST_SQL_DSN','tables':['public.facts']},'lake':{'kind':'s3','bucket':'safe-data','prefix':'team-a/'}}))
    with TestClient(app) as value:yield value

def test_catalog_hides_credentials_and_rejects_unlisted_tables(client):
    result=client.get('/api/connectors')
    assert result.status_code==200
    assert result.json()==[{'name':'warehouse','kind':'postgres','tables':['public.facts']},{'name':'lake','kind':'s3'}]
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
        def head_object(self,**kw):
            assert kw=={'Bucket':'safe-data','Key':'team-a/facts.csv'}
            return {'ContentLength':len(payload),'ETag':'"abc"'}
        def get_object(self,**kw):
            assert kw=={'Bucket':'safe-data','Key':'team-a/facts.csv','IfMatch':'"abc"'}
            return {'Body':Body(payload)}
    monkeypatch.setattr(connectors.boto3,'client',lambda *args,**kwargs:S3())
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
