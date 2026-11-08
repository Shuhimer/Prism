"""Area, complete-pair population, and native predicate mosaic contracts."""
import json

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.mosaic import run


def compute(con,sql):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config=ChartConfig.model_construct(kind='mosaic',x='a',group='b',aggregation='count')
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'mosaic','source_rows':n,'total_rows':n,'engine':'duckdb','note':''}),source


def assert_geometry_and_selection(result,source):
    n=result['mosaic']['valid_rows']
    assert sum(row['count'] for row in result['data'])==n
    assert sum((row['x1']-row['x0'])*(row['y1']-row['y0']) for row in result['data'])==pytest.approx(1)
    for row,choice in zip(result['data'],result['selections']):
        assert (row['x1']-row['x0'])*(row['y1']-row['y0'])==pytest.approx(row['count']/n)
        assert row['joint_fraction']==pytest.approx(row['count']/n)
        assert row['row_fraction']==pytest.approx(row['count']/row['row_total'])
        assert row['column_fraction']==pytest.approx(row['count']/row['column_total'])
        assert row['zero_area']==(row['count']==0)
        assert [item['column'] for item in choice['conditions']]==['a','b']
        where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
        count=source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]
        assert count==row['count']
    json.dumps(result,allow_nan=False)


def test_asymmetric_reference_with_zero_and_missing():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(a VARCHAR,b DOUBLE)')
        values=[('A',1)]*6+[('A',2)]*2+[('B',2)]*4+[('NA',1)]+[('',1)]+[(None,1),('A',None),('A',float('inf'))]
        con.executemany('INSERT INTO t VALUES (?,?)',values)
        result,source=compute(con,'SELECT * FROM t')
        assert result['mosaic']['valid_rows']==14
        assert result['mosaic']['excluded_rows']==3
        assert len(result['data'])==8
        assert result['mosaic']['row_labels']==['','A','B','NA']
        assert result['mosaic']['column_labels']==['1.0','2.0']
        assert any(row['zero_area'] for row in result['data'])
        assert_geometry_and_selection(result,source)


def test_native_precision_and_quoted_labels():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES (9007199254740992::HUGEINT,'a''b'),(9007199254740993::HUGEINT,'a''b'),(9007199254740993::HUGEINT,'NA')) t(a,b)"
        result,source=compute(con,sql)
        assert result['mosaic']['row_labels']==['9007199254740992','9007199254740993']
        assert_geometry_and_selection(result,source)
        decimal,_=compute(con,"SELECT * FROM (VALUES (1.000000000000000001::DECIMAL(38,18),true),(1.000000000000000002::DECIMAL(38,18),false)) t(a,b)")
        assert len(decimal['mosaic']['row_labels'])==2


@pytest.mark.parametrize('levels',[1,20,21])
def test_level_limits_and_zero_cells(levels):
    with duckdb.connect() as con:
        sql=f'SELECT i AS a,i AS b FROM range({levels}) t(i)'
        if levels==21:
            with pytest.raises(HTTPException,match='20'):compute(con,sql)
        else:
            result,source=compute(con,sql)
            assert len(result['data'])==levels**2
            assert sum(row['zero_area'] for row in result['data'])==levels**2-levels
            assert result['data'][-1]['x1']==1
            assert result['data'][-1]['y1']==1
            assert_geometry_and_selection(result,source)


def test_million_rows_no_sampling():
    with duckdb.connect() as con:
        result,_=compute(con,'SELECT i%2 a,i%3 b FROM range(1000000) t(i)')
        assert result['mosaic']['valid_rows']==1000000
        assert len(result['data'])==6
        assert sum(row['count'] for row in result['data'])==1000000


def test_actual_route_and_both_entrypoints(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'mosaic.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'a':['x','x','y','',None],'b':['p','q','q','p','p']}).write_parquet(stream)
    with TestClient(app) as client:
        upload=client.post('/api/datasets',files={'file':('mosaic.parquet',stream.getvalue())})
        assert upload.status_code==200,upload.text
        identifier=upload.json()['id']
        config=ChartConfig(kind='mosaic',x='a',group='b',aggregation='count')
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        assert response.json()['mosaic']['valid_rows']==4
        for row,choice in zip(result['data'],result['selections']):
            filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':choice['conditions']})
            assert filtered.status_code==200,filtered.text
            assert filtered.json()['source_rows']==row['count']
