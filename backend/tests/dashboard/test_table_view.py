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

@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_multi_sort_priority_projection_and_nulls(source, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    spec = TableQuery(columns=['id'], sort=[{'column':'label','direction':'asc'}, {'column':'amount','direction':'desc'}], limit=120)
    result = execution.query(source['id'],spec)
    expected = sorted(range(120),key=lambda i:("50%_'quoted'" if i==8 else 'Alpha' if i%2 else 'Beta',i))
    assert [row['id'] for row in result['rows']] == expected
    assert result['column_types']['id'] in {'BIGINT','INTEGER'}
    projected = execution.query(source['id'],TableQuery(columns=['amount'],sort=spec.sort,offset=37,limit=7))
    assert [row['amount'] for row in projected['rows']] == [1000-i for i in expected[37:44]]


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_typed_filter_operators(source,monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    for condition, expected in [
        ({'column':'label','operator':'not_contains','value':"%_'"},119),
        ({'column':'label','operator':'starts_with','value':'ALP'},60),
        ({'column':'label','operator':'ends_with','value':'ETA'},59),
        ({'column':'amount','operator':'gte','value':'999'},2),
        ({'column':'when','operator':'lte','value':'2026-01-02T00:00:00'},2),
    ]:
        result=execution.query(source['id'],TableQuery(table_filters=[condition]))
        assert result['total_rows']==expected
    for value in ['not a date','2026-99-01']:
        with pytest.raises(HTTPException):
            execution.query(source['id'],TableQuery(table_filters=[{'column':'when','operator':'eq','value':value}]))


def test_sort_validation_and_shared_permission_for_every_priority():
    from pydantic import ValidationError
    for cls in [TableQuery,TableBody]:
        with pytest.raises(ValidationError):cls(sort=[{'column':str(i)} for i in range(6)])
        with pytest.raises(ValidationError):cls(sort=[{'column':'same'},{'column':'same','direction':'desc'}])
        assert len(cls(sort=[{'column':str(i)} for i in range(5)]).sort)==5
    with pytest.raises(HTTPException):
        validate_table_view({'tableColumns':['shown']},TableBody(sort=[{'column':'shown'},{'column':'hidden'}]))

@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_header_brush_membership_exact_values_and_nulls(source,monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    for operator,values,expected in [
        ('in',['Alpha'],60),('not_in',['Alpha','Beta'],1),('in',["50%_'quoted'"],1),
    ]:
        result=execution.query(source['id'],TableQuery(table_filters=[{'column':'label','operator':operator,'values':values}]))
        assert result['total_rows']==expected
    values=storage.save('exact membership',pd.DataFrame({'n':pd.Series([9007199254740992,9007199254740993],dtype='int64'),'flag':[True,False],'when':pd.to_datetime(['2026-01-01','2026-01-02'])}))
    for column,selected in [('n',['9007199254740993']),('flag',['false']),('when',['2026-01-02T00:00:00'])]:
        result=execution.query(values['id'],TableQuery(columns=['n'],table_filters=[{'column':column,'operator':'in','values':selected}]))
        assert result['rows']==[{'n':9007199254740993}], (column,result['rows'])
    with pytest.raises(HTTPException):execution.query(values['id'],TableQuery(table_filters=[{'column':'n','operator':'in','values':['NaN']}]))


def test_membership_contract_bounds():
    from pydantic import ValidationError
    for values in [[],['x']*51,['x'*1001]]:
        with pytest.raises(ValidationError):TableQuery(table_filters=[{'column':'c','operator':'in','values':values}])


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_filtered_total_reuses_only_the_same_authorized_snapshot(source, monkeypatch, engine):
    from app import assets
    from app.features.tables import paging

    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    calls = []
    filtered_total = paging.filtered_total

    def track_count(key, *, offset, limit, page_size, count):
        def tracked():
            calls.append(offset)
            return count()
        return filtered_total(key, offset=offset, limit=limit, page_size=page_size, count=tracked)

    monkeypatch.setattr(paging, 'filtered_total', track_count)
    identifier = source['id']
    spec = TableQuery(
        columns=['id'], limit=2,
        table_filters=[{'column': 'label', 'operator': 'eq', 'value': 'Alpha'}],
    )
    first = execution.query(identifier, spec)
    assert (first['rows'], first['total_rows']) == ([{'id': 1}, {'id': 3}], 60)
    second = execution.query(identifier, spec.model_copy(update={'offset': 4, 'columns': ['amount']}))
    assert (second['rows'], second['total_rows']) == ([{'amount': 991}, {'amount': 989}], 60)
    assert calls == [0]

    # A different physical snapshot and different filter must count separately.
    new = storage.save('new snapshot', pd.DataFrame({'id': range(5), 'label': ['Alpha'] * 5}))
    assert execution.query(new['id'], spec)['total_rows'] == 5
    other_filter = spec.table_filters[0].model_copy(update={'value': 'Beta'})
    assert execution.query(identifier, spec.model_copy(update={'table_filters': [other_filter]}))['total_rows'] == 59
    assert calls == [0, 0, 0]

    visible = assets.visible

    def denied(kind, requested):
        if kind == 'dataset' and requested == identifier:
            raise HTTPException(410, 'Dataset has been trashed.')
        return visible(kind, requested)

    monkeypatch.setattr(assets, 'visible', denied)
    with pytest.raises(HTTPException) as exc:
        execution.query(identifier, spec)
    assert exc.value.status_code == 410


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
def test_filtered_total_distinguishes_last_page_from_offset_past_end(source, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    spec = TableQuery(
        columns=['id'], limit=2, offset=100,
        table_filters=[{'column': 'id', 'operator': 'gt', 'value': '115'}],
    )
    result = execution.query(source['id'], spec)
    assert (result['total_rows'], result['rows'], result['has_more']) == (4, [], False)

    # A short final page can provide an exact total even on the first request.
    condition = spec.table_filters[0].model_copy(update={'value': '114'})
    result = execution.query(source['id'], spec.model_copy(update={'offset': 4, 'table_filters': [condition]}))
    assert (result['total_rows'], result['rows'], result['has_more']) == (5, [{'id': 119}], False)
