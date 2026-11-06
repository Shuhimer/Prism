from datetime import datetime, timedelta
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage, execution
from app.query_models import TableQuery
from app.cluster.shared_boards import TableBody, validate_table_view


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE', raising=False)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path/'table.sqlite')
    rows = [{'id': i, 'amount': 1000-i, 'label': 'Alpha' if i % 2 else 'Beta', 'nullable': None if i % 3 else 'value', 'when': datetime(2026,1,1) + timedelta(days=i)} for i in range(120)]
    rows[8]['label'] = "50%_'quoted'"
    return storage.save('table', pd.DataFrame(rows))


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_filter_sort_before_window_and_projection(source, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    spec = TableQuery(columns=['id'], limit=4, offset=2, sort={'column':'amount','direction':'asc'}, table_filters=[{'column':'label','operator':'contains','value':'ALPHA'}])
    result = execution.query(source['id'], spec)
    assert result['total_rows'] == 60
    assert [row['id'] for row in result['rows']] == [115,113,111,109]
    assert result['basis']['filter_count'] == 1
    assert result['row_order'] == 'user_sorted'
    spec = TableQuery(columns=['id'], table_filters=[{'column':'label','operator':'contains','value':"%_'"}])
    assert execution.query(source['id'], spec)['rows'] == [{'id':8}]
    spec = TableQuery(columns=['id'], sort={'column':'when','direction':'desc'}, limit=1)
    assert execution.query(source['id'], spec)['rows'] == [{'id':119}]


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_null_numeric_cross_filter_and_empty_recovery(source, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    spec = TableQuery(columns=['id','amount'], filters=[{'column':'label','operator':'in','values':['Alpha']}], table_filters=[{'column':'nullable','operator':'is_null'},{'column':'amount','operator':'lt','value':'900'}], sort={'column':'id','direction':'asc'})
    result = execution.query(source['id'],spec)
    assert [r['id'] for r in result['rows']] == [101,103,107,109,113,115,119]
    assert result['basis']['filter_count'] == 3
    empty = execution.query(source['id'],TableQuery(table_filters=[{'column':'id','operator':'gt','value':'9000'}]))
    assert empty['total_rows'] == 0 and empty['rows'] == []
    assert execution.query(source['id'],TableQuery(limit=1))['total_rows'] == 120
    for changes in [{'sort': {'column':'absent'}}, {'table_filters':[{'column':'amount','operator':'gt','value':'NaN'}]}]:
        with pytest.raises(HTTPException) as error:
            execution.query(source['id'],TableQuery(**changes))
        assert error.value.status_code == 422


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_ties_and_null_last_keep_separate_column_windows_aligned(source, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    common = {'sort': {'column':'nullable','direction':'desc'}, 'limit':7, 'offset':38}
    full = execution.query(source['id'],TableQuery(columns=['id','nullable'],**common))
    projected = execution.query(source['id'],TableQuery(columns=['id'],**common))
    assert [r['id'] for r in full['rows']] == [r['id'] for r in projected['rows']]
    assert [r['nullable'] for r in full['rows']][:2] == ['value','value']
    assert all(r['nullable'] is None for r in full['rows'][2:])


def test_shared_table_can_only_sort_and_filter_its_own_disclosed_columns():
    widget = {'tableColumns':['shown']}
    validate_table_view(widget,TableBody(sort={'column':'shown'},table_filters=[{'column':'shown','operator':'contains','value':'a'}]))
    for spec in [TableBody(sort={'column':'hidden'}),TableBody(table_filters=[{'column':'hidden','operator':'is_null'}])]:
        with pytest.raises(HTTPException) as error: validate_table_view(widget,spec)
        assert error.value.status_code == 422


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_integer_filters_preserve_values_above_double_precision(source, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    data = storage.save('integer precision', pd.DataFrame({'big': pd.Series([9007199254740992,9007199254740993],dtype='int64')}))
    result = execution.query(data['id'],TableQuery(table_filters=[{'column':'big','operator':'eq','value':'9007199254740993'}]))
    assert result['rows'] == [{'big':9007199254740993}]


@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_table_http_and_preview_keep_exact_integer_tokens(source,monkeypatch,engine):
    import polars as pl
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.features.datasets.api import router
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    data=storage.save('wire integers',pl.DataFrame({'id':pl.Series([9007199254740992,9007199254740993,-9007199254740993],dtype=pl.Int64),'measure':[1.5,2.5,3.5]}).to_pandas())
    app=FastAPI();app.include_router(router)
    with TestClient(app) as client:
        preview=client.get(f'/api/datasets/{data["id"]}').json()['preview']
        assert preview[1]['id']=='9007199254740993'
        response=client.post(f'/api/datasets/{data["id"]}/query',json={'columns':['id','measure'],'sort':{'column':'id','direction':'asc'}}).json()
        assert [r['id'] for r in response['rows']]==['-9007199254740993','9007199254740992','9007199254740993']
        assert response['rows'][2]['measure']==2.5
        selected=client.post(f'/api/datasets/{data["id"]}/query',json={'filters':[{'column':'id','operator':'in','values':[response['rows'][2]['id']]}]}).json()
        assert selected['rows']==[{'id':'9007199254740993','measure':2.5}]
