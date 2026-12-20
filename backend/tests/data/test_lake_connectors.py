from ..support.connectors import configure_connectors
import json

import pyarrow as pa
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import lake_connectors, storage
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path/'lake.sqlite3')
    with TestClient(app) as test_client:
        yield test_client


def _configure(monkeypatch, alias, entry):
    configure_connectors(monkeypatch, {alias: entry})


def test_delta_real_snapshot(client, tmp_path, monkeypatch):
    from deltalake import write_deltalake
    location = tmp_path/'delta'
    write_deltalake(location, pa.table({'id':[1,2], 'value':[2.5,3.5]}))
    _configure(monkeypatch, 'lake', {'kind':'delta','tables':['facts'],'tables_map':{'facts':str(location)}})
    assert [{k:v for k,v in item.items() if k!='capabilities'} for item in client.get('/api/connectors').json()] == [{'name':'lake','kind':'delta','revision':0,'tables':['facts']}]
    with pytest.raises(HTTPException) as blocked:
        lake_connectors.import_table({'connection':'lake','table':'secret','name':'bad','timeout_seconds':60})
    assert blocked.value.status_code == 403
    result = lake_connectors.import_table({'connection':'lake','table':'facts','name':'Delta facts','timeout_seconds':60})
    assert result['rows'] == 2
    assert client.get(f'/api/datasets/{result["id"]}').json()['rows'] == 2


def test_iceberg_real_snapshot(client, tmp_path, monkeypatch):
    from pyiceberg.catalog.sql import SqlCatalog
    warehouse = tmp_path/'warehouse'
    warehouse.mkdir()
    properties = {'type':'sql','uri':'sqlite:///'+str(tmp_path/'catalog.db'),'warehouse':'file://'+str(warehouse)}
    catalog = SqlCatalog('ice', **properties)
    catalog.create_namespace('analytics')
    table = catalog.create_table('analytics.facts', pa.schema([('id',pa.int64()),('value',pa.float64())]))
    table.append(pa.table({'id':[1,2],'value':[4.0,5.0]}))
    _configure(monkeypatch, 'ice', {'kind':'iceberg','tables':['analytics.facts'],'catalog_properties':properties})
    result = lake_connectors.import_table({'connection':'ice','table':'analytics.facts','name':'Iceberg facts','timeout_seconds':60})
    assert result['rows'] == 2
    assert client.get(f'/api/datasets/{result["id"]}').json()['rows'] == 2


def test_rest_scoped_pages(client, monkeypatch):
    import requests
    _configure(monkeypatch, 'partner', {'kind':'rest','base_url':'https://example.org/api','tables':['orders'],'resources':{'orders':'/orders'},'token_env':'PRISM_PARTNER_TOKEN'})
    monkeypatch.setenv('PRISM_PARTNER_TOKEN','secret-token')
    calls=[]
    class Response:
        headers={}
        is_redirect=False
        def __init__(self,payload): self.payload=payload
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def raise_for_status(self): pass
        def iter_content(self, size): yield json.dumps(self.payload).encode()
    class Session:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def get(self,url,**kwargs):
            calls.append((url,kwargs))
            return Response({'items':[{'id':len(calls),'value':float(len(calls))}], 'next_cursor':'next' if len(calls)==1 else None})
    from app import net_safety
    monkeypatch.setattr(net_safety,'safe_session',lambda:Session())
    monkeypatch.setattr(net_safety,'validate_endpoint',lambda url:None)
    result = lake_connectors.import_table({'connection':'partner','table':'orders','name':'REST orders','timeout_seconds':15})
    assert result['rows']==2
    assert len(calls)==2 and calls[1][1]['params']=={'cursor':'next'}
    assert all(call[0]=='https://example.org/api/orders' for call in calls)
    assert all(call[1]['headers']['Authorization']=='Bearer secret-token' for call in calls)
    assert 'secret-token' not in client.get('/api/connectors').text


def test_bigquery_snapshot_query_and_billing_cap(client, monkeypatch):
    from google.cloud import bigquery
    _configure(monkeypatch,'bq',{'kind':'bigquery','tables':['project.dataset.facts'],'billing_project':'billing','location':'US','maximum_bytes_billed':123456})
    seen={}
    class Row:
        def items(self): return [('id',1),('value',2.5)]
    class Job:
        def result(self,timeout,page_size):
            assert timeout > 0 and page_size == 8192
            return [Row()]
    class Client:
        def __init__(self,project): assert project=='billing'
        def query(self,query,job_config,location,timeout):
            seen['query']=query
            assert job_config.maximum_bytes_billed==123456 and location=='US' and timeout==60
            return Job()
    monkeypatch.setattr(bigquery,'Client',Client)
    result=lake_connectors.import_table({'connection':'bq','table':'project.dataset.facts','name':'BigQuery facts','timeout_seconds':60})
    assert result['rows']==1
    assert 'FOR SYSTEM_TIME AS OF' in seen['query'] and '`project.dataset.facts`' in seen['query']


def test_bigquery_storage_arrow_batches(client, monkeypatch):
    from google.cloud import bigquery, bigquery_storage
    _configure(monkeypatch,'bq',{'kind':'bigquery','tables':['project.dataset.facts']})
    seen=[]
    class Storage:
        transport=type('Transport',(),{'close':lambda self:seen.append('closed')})()
    class Rows:
        def to_arrow_iterable(self,**kwargs):
            assert kwargs['max_queue_size']==2 and kwargs['max_stream_count']==1
            yield pa.RecordBatch.from_pylist([{'id':1,'value':2.0}])
    class Job:
        def result(self,**kwargs): return Rows()
    class Client:
        def __init__(self,**kwargs): pass
        def query(self,*args,**kwargs): return Job()
    monkeypatch.setattr(bigquery,'Client',Client)
    monkeypatch.setattr(bigquery_storage,'BigQueryReadClient',Storage)
    result=lake_connectors.import_table({'connection':'bq','table':'project.dataset.facts','name':'BigQuery arrow','timeout_seconds':60})
    assert result['rows']==1 and seen==['closed']


def test_athena_paginated_typed_results(client, monkeypatch):
    import boto3
    _configure(monkeypatch,'athena',{'kind':'athena','tables':['AwsDataCatalog.analytics.facts'],'workgroup':'readonly','output_location':'s3://result-bucket/prism/'})
    seen=[]
    columns=[{'Name':'id','Type':'bigint'},{'Name':'value','Type':'double'}]
    class Athena:
        def start_query_execution(self,**kwargs):
            seen.append(kwargs)
            return {'QueryExecutionId':'query-1'}
        def get_query_execution(self,**kwargs): return {'QueryExecution':{'Status':{'State':'SUCCEEDED'}}}
        def get_query_results(self,**kwargs):
            header={'Data':[{'VarCharValue':'id'},{'VarCharValue':'value'}]}
            row={'Data':[{'VarCharValue':'7'},{'VarCharValue':'2.5'}]}
            return {'ResultSet':{'ResultSetMetadata':{'ColumnInfo':columns},'Rows':[header,row]}}
        def stop_query_execution(self,**kwargs): pytest.fail('successful query should not be stopped')
    monkeypatch.setattr(boto3,'client',lambda *args,**kwargs:Athena())
    result=lake_connectors.import_table({'connection':'athena','table':'AwsDataCatalog.analytics.facts','name':'Athena facts','timeout_seconds':60})
    assert result['rows']==1
    assert seen[0]['WorkGroup']=='readonly'
    assert seen[0]['QueryString']=='SELECT * FROM "AwsDataCatalog"."analytics"."facts"'


def test_cluster_dispatch_new_table_kind(monkeypatch):
    from app.cluster import operations, repository
    assert 'connector_table' in repository.KINDS
    monkeypatch.setattr(lake_connectors,'import_table',lambda spec:{'id':'snapshot-1'})
    assert operations.execute('connector_table',{'spec':{'connection':'lake','table':'facts','name':'x'}})=={'dataset_id':'snapshot-1'}


@pytest.mark.parametrize('kind', ['iceberg','delta','bigquery','athena','rest'])
def test_new_endpoint_allowlist_and_timeout(client, monkeypatch, kind):
    _configure(monkeypatch,'new',{'kind':kind,'tables':['allowed']})
    assert client.post('/api/connectors/table',json={'connection':'new','table':'denied','name':'x'}).status_code==403
    assert client.post('/api/connectors/table',json={'connection':'new','table':'allowed','name':'x','timeout_seconds':0}).status_code==422


@pytest.mark.parametrize('path', ['//host/orders', '/%2e%2e/orders', '/orders?token=x', '/orders#ignored', '/a\\b'])
def test_invalid_rest_resource_is_rejected_before_requests(path):
    from app.features.connections.http_target import rest_request

    with pytest.raises(HTTPException) as error:
        rest_request({'base_url': 'https://example.org', 'resources': {'orders': path}}, 'orders', 'sensitive')
    assert error.value.status_code == 503
    assert 'sensitive' not in str(error.value)
