"""Contracts for server-side joins, virtual pivots and bounded queries."""
import io
import json
import time
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import storage
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_IMPORT_ROOT', str(tmp_path / 'inbox'))
    (tmp_path / 'inbox').mkdir()
    return tmp_path


def upload(rows, name='data.json'):
    response = client.post('/api/datasets', files={'file': (name, json.dumps(rows).encode())})
    assert response.status_code == 200, response.text
    return response.json()


def query(identifier, **body):
    return client.post(f'/api/datasets/{identifier}/query', json=body)


def test_left_join_duplicate_names_and_null_keys():
    left = upload([{'key': 1, 'value': 10}, {'key': 2, 'value': 20}, {'key': None, 'value': 30}])
    right = upload([{'key': 1, 'value': 'matched'}, {'key': None, 'value': 'null must not match'}])
    response = client.post('/api/datasets/join', json={'name': 'combined', 'left_id': left['id'], 'right_id': right['id'], 'how': 'left', 'keys': [{'left': 'key', 'right': 'key'}]})
    assert response.status_code == 200, response.text
    joined = response.json()
    assert joined['kind'] == 'join'
    assert joined['rows'] == 3
    assert {'value', 'right__value'} <= {column['name'] for column in joined['columns']}
    rows = query(joined['id'], columns=['key', 'value', 'right__value'], limit=10).json()['rows']
    assert {row['value']: row['right__value'] for row in rows} == {10: 'matched', 20: None, 30: None}
    with storage.connect() as connection:
        record = connection.execute('SELECT definition FROM datasets WHERE id=?', (joined['id'],)).fetchone()
    assert json.loads(record[0])['kind'] == 'join'


def test_join_rejects_unintended_fanout():
    left = upload([{'key': 1, 'value': 10}])
    right = upload([{'key': 1, 'other': 'a'}, {'key': 1, 'other': 'b'}])
    spec = {'name': 'fanout', 'left_id': left['id'], 'right_id': right['id'], 'keys': [{'left': 'key', 'right': 'key'}]}
    assert client.post('/api/datasets/join', json=spec).status_code == 422
    spec['relationship'] = 'many_to_many'
    response = client.post('/api/datasets/join', json=spec)
    assert response.status_code == 200
    assert response.json()['rows'] == 2


def test_virtual_pivot_filters_before_aggregation_and_stays_chartable():
    source = upload([{'day':'D1','metric':'sales','amount':10,'region':'A'}, {'day':'D1','metric':'sales','amount':20,'region':'A'}, {'day':'D1','metric':'cost','amount':4,'region':'A'}, {'day':'D1','metric':'sales','amount':999,'region':'B'}, {'day':'D2','metric':'cost','amount':7,'region':'A'}])
    spec = {'name':'metrics','rows':['day'],'column':'metric','value':'amount','values':['sales','cost'],'aggregation':'sum','filters':[{'column':'region','operator':'in','values':['A']}]}
    response = client.post(f"/api/datasets/{source['id']}/pivot", json=spec)
    assert response.status_code == 200, response.text
    pivot = response.json()
    assert pivot['kind'] == 'pivot'
    assert pivot['rows'] == 2
    rows = query(pivot['id'], limit=10).json()['rows']
    by_day = {row['day']:row for row in rows}
    assert by_day['D1']['sales'] == 30
    assert by_day['D1']['cost'] == 4
    assert by_day['D2']['sales'] is None
    chart = client.post(f"/api/datasets/{pivot['id']}/chart", json={'kind':'bar','x':'day','y':'sales'})
    assert chart.status_code == 200
    assert chart.json()['source_rows'] == 2


def test_query_is_bounded_and_identifiers_are_quoted():
    dataset = upload([{'weird"column':i,'group':'a\'b'} for i in range(20)])
    response = query(dataset['id'], columns=['weird"column'], limit=5)
    assert response.status_code == 200, response.text
    assert len(response.json()['rows']) == 5
    assert response.json()['has_more'] is True
    assert query(dataset['id'], columns=['x); DROP TABLE datasets;--']).status_code == 422
    assert query(dataset['id'], limit=1001).status_code == 422
    filtered = query(dataset['id'], filters=[{'column':'group','operator':'in','values':["a'b"]}],limit=5)
    assert len(filtered.json()['rows']) == 5


def test_normal_chart_and_profile_never_load_full_pandas_frame(monkeypatch):
    dataset = upload([{'category':'A','value':1},{'category':'B','value':2}])
    monkeypatch.setattr(storage,'load',lambda *_args, **_kwargs: pytest.fail('Full pandas load on the query path'))
    assert client.get(f"/api/datasets/{dataset['id']}").status_code == 200
    assert client.post(f"/api/datasets/{dataset['id']}/chart",json={'kind':'bar','x':'category','y':'value'}).status_code == 200
    assert query(dataset['id'],limit=1).status_code == 200


def wait_job(identifier):
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        response=client.get(f'/api/jobs/{identifier}')
        assert response.status_code == 200,response.text
        job=response.json()
        if job['status'] in {'succeeded','failed'}: return job
        time.sleep(.02)
    pytest.fail('Background import did not finish')


def test_partitioned_server_import_and_async_job(catalog):
    root=catalog/'inbox'/'partitioned'
    for region in ['A','B']:
        folder=root/f'region={region}'
        folder.mkdir(parents=True)
        pd.DataFrame({'value':range(200)}).to_parquet(folder/'part.parquet',index=False)
    response=client.post('/api/imports',json={'path':'partitioned','name':'partitioned import'})
    assert response.status_code == 202,response.text
    job=wait_job(response.json()['id'])
    assert job['status']=='succeeded',job
    dataset=client.get(f"/api/datasets/{job['result']['dataset_id']}").json()
    assert dataset['rows']==400
    assert 'region' in {column['name'] for column in dataset['columns']}
    assert client.post('/api/imports',json={'path':'../../outside.parquet'}).status_code==422


def test_large_parquet_not_rejected_at_old_50000_row_limit():
    stream=io.BytesIO()
    pd.DataFrame({'category':['A']*100_001,'value':[2]*100_001}).to_parquet(stream,index=False)
    response=client.post('/api/datasets',files={'file':('large.parquet',stream.getvalue())})
    assert response.status_code==200,response.text
    dataset=response.json()
    assert dataset['rows']==100_001
    assert len(dataset['preview'])==100
    chart=client.post(f"/api/datasets/{dataset['id']}/chart",json={'kind':'bar','x':'category','y':'value'})
    assert chart.json()['data']==[{'label':'A','value':200002}]


def test_zero_copy_snapshot_detects_external_mutation(catalog):
    path=catalog/'inbox'/'external.parquet'
    pd.DataFrame({'key':[1,2],'value':[10,20]}).to_parquet(path,index=False)
    initial=client.post('/api/imports',json={'path':'external.parquet'})
    job=wait_job(initial.json()['id']);assert job['status']=='succeeded'
    identifier=job['result']['dataset_id']
    definition=storage.definition(identifier)
    assert 'external_files' in definition
    assert not (catalog/'files').exists()
    assert query(identifier,limit=2).status_code==200
    pd.DataFrame({'key':[1,2,3],'value':[10,20,30]}).to_parquet(path,index=False)
    assert query(identifier,limit=2).status_code==409
    assert client.get(f'/api/datasets/{identifier}').status_code==409


@pytest.mark.parametrize('how,expected',[('inner',1),('left',2),('right',2),('full',3)])
def test_join_modes_and_compound_keys(how,expected):
    left=upload([{'a':1,'b':'X','value':10},{'a':1,'b':'Y','value':20}])
    right=upload([{'a':1,'b':'X','name':'match'},{'a':1,'b':'Z','name':'right-only'}])
    response=client.post('/api/datasets/join',json={'left_id':left['id'],'right_id':right['id'],'how':how,'keys':[{'left':'a','right':'a'},{'left':'b','right':'b'}]})
    assert response.status_code==200,response.text
    assert response.json()['rows']==expected


def test_pivot_value_quotes_are_not_sql():
    key="sales'); DROP TABLE datasets;--"
    source=upload([{'day':'A','metric':key,'value':10},{'day':'A','metric':'cost','value':3}])
    response=client.post(f"/api/datasets/{source['id']}/pivot",json={'rows':['day'],'column':'metric','value':'value','values':[key,'cost']})
    assert response.status_code==200,response.text
    row=query(response.json()['id'],limit=1).json()['rows'][0]
    assert row[key]==10 and row['cost']==3
    assert client.get('/api/datasets').status_code==200


def test_excel_late_non_null_values_do_not_break_streaming_schema():
    import openpyxl
    workbook=openpyxl.Workbook(write_only=True);sheet=workbook.create_sheet()
    sheet.append(['id','late_value'])
    for index in range(10001):sheet.append([index,None if index<10000 else 12])
    stream=io.BytesIO();workbook.save(stream)
    response=client.post('/api/datasets',files={'file':('late.xlsx',stream.getvalue())})
    assert response.status_code==200,response.text
    dataset=response.json()
    assert dataset['rows']==10001
    col=next(col for col in dataset['columns'] if col['name']=='late_value')
    assert col['missing']==10000 and col['numeric']


def test_legacy_blob_catalog_migrates_without_changing_ids(catalog):
    import sqlite3
    stream=io.BytesIO();pd.DataFrame({'value':[1,2]}).to_parquet(stream,index=False)
    with sqlite3.connect(storage.DB_PATH) as connection:
        connection.execute('CREATE TABLE datasets (id TEXT PRIMARY KEY,name TEXT,created_at TEXT,rows INTEGER,columns INTEGER,content BLOB NOT NULL)')
        connection.execute('INSERT INTO datasets VALUES (?,?,?,?,?,?)',('old-id','old-data','2026-01-01',2,1,stream.getvalue()))
    dataset=client.get('/api/datasets/old-id')
    assert dataset.status_code==200,dataset.text
    assert dataset.json()['id']=='old-id' and dataset.json()['rows']==2
    with storage.connect() as connection: assert connection.execute('SELECT length(content) FROM datasets WHERE id=?',('old-id',)).fetchone()[0]==0


@pytest.mark.parametrize('method',['kmeans','pca'])
def test_incremental_learning_consumes_even_one_row_final_batch(method):
    count=106497  # 13*8192+1: final tail must not be silently dropped.
    stream=io.BytesIO()
    pd.DataFrame({'x':range(count),'y':[i%13 for i in range(count)]}).to_parquet(stream,index=False)
    dataset=client.post('/api/datasets',files={'file':('stream.parquet',stream.getvalue())}).json()
    response=client.post(f"/api/datasets/{dataset['id']}/analysis",json={'method':method,'features':['x','y'],'k':3})
    assert response.status_code==200,response.text
    assert response.json()['training_rows']==count
    assert response.json()['used_rows']==count
    assert len(response.json()['plot']['data'])<=5000


def test_large_nonincremental_model_uses_automatic_or_explicit_sampling():
    stream=io.BytesIO();pd.DataFrame({'x':range(100001),'y':range(100001)}).to_parquet(stream,index=False)
    dataset=client.post('/api/datasets',files={'file':('large.parquet',stream.getvalue())}).json()
    body={'method':'isolation_forest','features':['x','y']}
    automatic=client.post(f"/api/datasets/{dataset['id']}/analysis",json=body)
    assert automatic.status_code==200,automatic.text
    assert automatic.json()['sampled'] is True
    assert 0 < automatic.json()['sample_rows'] < automatic.json()['source_rows'] == 100001
    body.update(execution_mode='sample',sample_size=1000)
    response=client.post(f"/api/datasets/{dataset['id']}/analysis",json=body)
    assert response.status_code==200,response.text
    assert response.json()['sampled'] is True
    assert response.json()['sample_rows']==1000
    assert response.json()['source_rows']==100001


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_both_engines_agree_on_filtered_virtual_pivot(monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    source=upload([{'day':'A','metric':'m1','value':1.25},{'day':'A','metric':'m1','value':2.25},{'day':'B','metric':'m2','value':7}])
    pivot=client.post(f"/api/datasets/{source['id']}/pivot",json={'rows':['day'],'column':'metric','value':'value','values':['m1','m2']}).json()
    result=query(pivot['id'],filters=[{'column':'day','operator':'in','values':['A']}]).json()
    assert result['engine']==backend
    assert result['rows']==[{'day':'A','m1':3.5,'m2':None}]


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_all_null_join_key_does_not_match_nonnull_keys(monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    left=upload([{'key':None,'amount':10}]);right=upload([{'key':1,'name':'customer'}])
    response=client.post('/api/datasets/join',json={'left_id':left['id'],'right_id':right['id'],'keys':[{'left':'key','right':'key'}]})
    assert response.status_code==200,response.text
    rows=query(response.json()['id']).json()['rows']
    assert len(rows)==1 and rows[0]['amount']==10 and rows[0]['name'] is None


def test_categorical_parquet_key_joins_json_string_key():
    stream=io.BytesIO();pd.DataFrame({'key':pd.Categorical(['A','B']),'value':[1,2]}).to_parquet(stream,index=False)
    left=client.post('/api/datasets',files={'file':('category.parquet',stream.getvalue())}).json()
    right=upload([{'key':'A','name':'joined'}])
    response=client.post('/api/datasets/join',json={'left_id':left['id'],'right_id':right['id'],'keys':[{'left':'key','right':'key'}]})
    assert response.status_code==200,response.text
    rows=query(response.json()['id']).json()['rows']
    assert {row['value']:row['name'] for row in rows}=={1:'joined',2:None}


def test_async_join_failure_is_terminal_and_queue_remains_usable():
    left=upload([{'key':1,'value':10}]);right=upload([{'key':1,'name':'A'},{'key':1,'name':'B'}])
    spec={'left_id':left['id'],'right_id':right['id'],'keys':[{'left':'key','right':'key'}]}
    response=client.post('/api/datasets/join?background=true',json=spec)
    assert response.status_code==202
    job=wait_job(response.json()['id'])
    assert job['status']=='failed' and job['error']
    spec['relationship']='many_to_many'
    response=client.post('/api/datasets/join?background=true',json=spec)
    job=wait_job(response.json()['id'])
    assert job['status']=='succeeded' and job['result']['dataset_id']
    assert client.get('/api/jobs').status_code==200


def test_incremental_results_preserve_feature_names_that_match_output_fields():
    stream=io.BytesIO()
    pd.DataFrame({'source_row':range(100001),'analysis_cluster':[index%7 for index in range(100001)]}).to_parquet(stream,index=False)
    source=client.post('/api/datasets',files={'file':('collision.parquet',stream.getvalue())}).json()
    response=client.post(f"/api/datasets/{source['id']}/analysis",json={'method':'kmeans','features':['source_row','analysis_cluster'],'k':2})
    assert response.status_code==200,response.text
    table=response.json()['tables'][1]
    assert {'source_row','analysis_cluster','_source_row','_analysis_cluster'}<=set(table['columns'])
    assert table['rows'][0]['source_row']==0
    assert table['rows'][0]['analysis_cluster']==0


def test_duckdb_timeout_releases_query_slot_and_temporary_files(catalog,monkeypatch):
    import duckdb
    import polars as pl
    from fastapi import HTTPException

    from app import engine, polars_engine, query_runtime

    assert engine.SLOTS is polars_engine.SLOTS is query_runtime.SLOTS
    monkeypatch.setattr(query_runtime, 'QUEUE_WAIT_SECONDS', 0)
    monkeypatch.setenv('DATA_VIZ_QUERY_TIMEOUT','0.2')
    with pytest.raises(HTTPException) as error:
        with engine.session() as connection:
            connection.execute('SELECT sum(cos(i)) FROM range(1000000000) t(i)').fetchone()
    assert error.value.status_code==408
    assert isinstance(error.value.__cause__, duckdb.InterruptException)
    assert not list((catalog/'query-tmp').iterdir())
    monkeypatch.setenv('DATA_VIZ_QUERY_TIMEOUT','2')
    with engine.session() as connection:
        assert connection.execute('SELECT 1').fetchone()[0]==1
        assert polars_engine.collect(pl.LazyFrame({'value': [1]})).item() == 1


def test_query_admission_timeout_is_shared_and_leaves_both_slots_available(monkeypatch):
    import polars as pl
    from fastapi import HTTPException

    from app import engine, polars_engine, query_runtime

    monkeypatch.setattr(query_runtime, 'QUEUE_WAIT_SECONDS', 0)
    frame = pl.LazyFrame({'value': [1]})
    with engine.session() as left, engine.session():
        with pytest.raises(HTTPException) as sql_error:
            with engine.session():
                pytest.fail('DuckDB acquired a third query slot')
        with pytest.raises(HTTPException) as polars_error:
            polars_engine.collect(frame)
        assert sql_error.value.status_code == polars_error.value.status_code == 503
        assert left.execute('SELECT 1').fetchone() == (1,)

    with engine.session() as connection:
        assert connection.execute('SELECT 1').fetchone() == (1,)
        assert polars_engine.collect(frame).item() == 1


def test_join_rejects_repeated_key_roles_before_execution():
    from pydantic import ValidationError
    from app.query_models import JoinSpec
    with pytest.raises(ValidationError,match='repeat'):
        JoinSpec(left_id='a',right_id='b',keys=[{'left':'id','right':'key'},{'left':'id','right':'other'}])
