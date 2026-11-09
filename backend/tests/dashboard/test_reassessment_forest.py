"""Supplied reported intervals, full valid population and native tuple identity."""
from decimal import Decimal
import json
import duckdb
import pytest
from fastapi import HTTPException
from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.forest import run


def compute(con,sql,reference=None):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    c=ChartConfig(kind='forest',x='label',y='estimate',lower='lo',upper='hi',forest_reference=reference)
    source=Source(con,sql,columns,c)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'forest','source_rows':n,'total_rows':n,'note':''}),source


def replay(r,s):
    for row,choice in zip(r['data'],r['selections']):
        assert [c['column'] for c in choice['conditions']]==['label','estimate','lo','hi']
        where=engine.where([CrossFilter(**c) for c in choice['conditions']],s.columns)
        assert s.connection.execute(f'SELECT count(*) FROM ({s.sql}) WHERE {where}').fetchone()[0]==row['matching_tuple_rows']
    json.dumps(r,allow_nan=False)


def test_duplicate_lanes_supplied_bounds_and_reference_not_fitted():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES('study',2.,1.,3.),('study',2.,1.,3.),('other',9.,4.,5.)) t(label,estimate,lo,hi)",1)
        assert len(r['data'])==3 and len({row['lane'] for row in r['data']})==3
        assert sorted(row['matching_tuple_rows'] for row in r['data'])==[1,2,2]
        assert r['forest']['reference_value']==1 and r['forest']['valid_rows']==3
        assert Decimal(next(row for row in r['data'] if row['category_value']=='other')['estimate_text'])==9
        replay(r,s)


def test_invalid_receipts_null_literal_labels_and_source_population():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES(NULL::VARCHAR,2.,1.,3.),('(결측)',2.,1.,3.),('',2.,1.,3.),('missing',NULL,1.,3.),('inf','Infinity'::DOUBLE,1.,3.),('reverse',2.,3.,1.)) t(label,estimate,lo,hi)"
        r,s=compute(con,sql)
        assert r['forest']['source_rows']==6 and r['forest']['valid_rows']==3 and r['forest']['excluded_rows']==3
        assert r['forest']['exclusions']=={'missing_numeric':1,'nonfinite_numeric':1,'reversed_bounds':1}
        assert len({row['label'] for row in r['data']})==3
        replay(r,s)


@pytest.mark.parametrize('kind',['HUGEINT','DECIMAL(38,0)'])
def test_native_precision_and_close_interval_geometry(kind):
    with duckdb.connect() as con:
        r,s=compute(con,f'''SELECT 'a' AS "label",10000000000000000000000000000000000001::{kind} AS estimate,10000000000000000000000000000000000000::{kind} AS lo,10000000000000000000000000000000000002::{kind} AS hi''')
        row=r['data'][0]
        assert row['lower']<row['estimate']<row['upper']
        assert Decimal(row['estimate_text'])-Decimal(row['lower_text'])==1
        assert r['forest']['coordinate_origin_text']!='0'
        replay(r,s)


def test_extremes_subnormals_and_float_zero_aliases():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES('big',0.::DOUBLE,-1.7e308::DOUBLE,1.7e308::DOUBLE),('tiny',1e-320::DOUBLE,0.,2e-320::DOUBLE),('zero',-0.0::DOUBLE,-0.0::DOUBLE,0.0::DOUBLE),('zero',0.0::DOUBLE,0.0::DOUBLE,-0.0::DOUBLE)) t(label,estimate,lo,hi)",0)
        assert r['forest']['valid_rows']==4
        assert any(row['matching_tuple_rows']==2 for row in r['data'])
        replay(r,s)


@pytest.mark.parametrize('n',[500,501])
def test_full_valid_row_cap_is_not_sampling(n):
    with duckdb.connect() as con:
        sql=f'''SELECT 'same' AS "label",i::DOUBLE AS estimate,i-1. AS lo,i+1. AS hi FROM range({n}) t(i)'''
        if n==501:
            with pytest.raises(HTTPException,match='500'):compute(con,sql)
        else:
            r,_=compute(con,sql)
            assert len(r['data'])==500 and r['forest']['displayed_rows']==500

def test_actual_api_both_entrypoints_native_tuple_replay_and_permissions(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts,execution
    from app.query_models import TableQuery
    from app.main import app
    from app.cluster.shared_boards import selectable_columns
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'forest.sqlite3')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    stream=io.BytesIO()
    pl.DataFrame({'label':['same','same','outside','invalid'],
                  'estimate':[9007199254740993,9007199254740993,9,None],
                  'lo':[9007199254740992,9007199254740992,4,0],
                  'hi':[9007199254740994,9007199254740994,5,1]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('forest.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='forest',x='label',y='estimate',lower='lo',upper='hi',forest_reference=0)
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        assert result['forest']['valid_rows']==3 and result['forest']['excluded_rows']==1
        roles=selectable_columns([{'id':'f','datasetId':identifier,'config':config.model_dump()}],identifier,
                                 {'label':'VARCHAR','estimate':'BIGINT','lo':'BIGINT','hi':'BIGINT'})
        assert roles=={key:{'in'} for key in ['label','estimate','lo','hi']}
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        for row,choice in zip(result['data'],result['selections']):
            target=ChartConfig(kind='bar',x='label',y='estimate',aggregation='count',cross_filters=choice['conditions'])
            for prepare in [sql_charts.prepare,polars_charts.prepare]:
                assert prepare(identifier,target)['source_rows']==row['matching_tuple_rows']
            table=execution.query(identifier,TableQuery(columns=['label','estimate'],filters=[CrossFilter(**c) for c in choice['conditions']]))
            assert table['total_rows']==row['matching_tuple_rows']
