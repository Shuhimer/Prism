"""Independent references for paired, category mean comparisons."""
from decimal import Decimal, localcontext
import json
import math

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig, display_categories
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.dumbbell import run


def compute(con, sql, **options):
    config=ChartConfig.model_construct(kind='dumbbell',x='g',y='a',secondary_y='b',aggregation='mean',**options)
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    result=run(source,{'kind':'dumbbell','source_rows':n,'total_rows':n,'engine':'duckdb','note':''})
    return result,source


def replay(result,source):
    for row,choice in zip(result['data'],result['selections']):
        where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
        count=source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]
        assert count==row['count']+row['excluded_rows']
        assert len(choice['conditions'])==1
        assert choice['conditions'][0]['column']=='g'


def test_complete_pairs_null_and_literal_selection():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(g VARCHAR,a DOUBLE,b DOUBLE)')
        con.executemany('INSERT INTO t VALUES (?,?,?)',[(None,1,3),(None,3,7),(None,100,None),('(결측)',2,1),('',None,8),('none',float('inf'),2)])
        result,source=compute(con,'SELECT * FROM t')
        row=next(row for row in result['data'] if row['x'] is None)
        assert (row['value'],row['secondary'],row['delta'],row['count'],row['excluded_rows'])==(2,5,3,2,1)
        assert result['comparison']['valid_rows']==3
        assert result['comparison']['excluded_rows']==3
        assert len(result['comparison']['excluded_categories'])==2
        replay(result,source)
        shown=display_categories(result)
        assert {row['label'] for row in shown['data']}=={'(결측)','"(결측)"'}
        json.dumps(shown,allow_nan=False)
        excluded_only,_=compute(con,"SELECT * FROM (VALUES (NULL::VARCHAR,NULL::DOUBLE,1.0),('(결측)',2.0,3.0)) t(g,a,b)")
        assert excluded_only['comparison']['excluded_categories'][0]['label']=='(결측)'
        assert excluded_only['comparison']['excluded_categories'][0]['category'] is None
        assert excluded_only['data'][0]['label']=='"(결측)"'


def test_independent_scale_numeric_reference_and_overflow():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(g VARCHAR,a DOUBLE,b DOUBLE)')
        rows=[('scale',1e308,1e-300),('scale',1e308,3e-300),('overflow',-1.7e308,1.7e308),('overflow',-1.7e308,1.7e308),('zero',0,0),('cancel',-1.7e308,1),('cancel',1.7e308,3)]
        con.executemany('INSERT INTO t VALUES (?,?,?)',rows)
        result,source=compute(con,'SELECT * FROM t')
        with localcontext() as context:
            context.prec=700
            for row in result['data']:
                source_rows=[item for item in rows if item[0]==row['label']]
                expected=[float(sum(Decimal.from_float(item[column]) for item in source_rows)/len(source_rows)) for column in (1,2)]
                assert row['value']==pytest.approx(expected[0],rel=1e-14,abs=0)
                assert row['secondary']==pytest.approx(expected[1],rel=1e-14,abs=0)
                assert math.isfinite(row['value']) and math.isfinite(row['secondary'])
        overflow=next(row for row in result['data'] if row['label']=='overflow')
        assert overflow['delta'] is None and overflow['delta_status']=='overflow'
        json.dumps(result,allow_nan=False)
        replay(result,source)


@pytest.mark.parametrize('categories',[200,201])
def test_global_category_limit_includes_invalid_only(categories):
    with duckdb.connect() as con:
        sql=f'SELECT CASE WHEN i=0 THEN NULL ELSE i::VARCHAR END g, CASE WHEN i=1 THEN NULL ELSE 1.0 END a,2.0 b FROM range({categories}) t(i)'
        if categories==201:
            with pytest.raises(HTTPException,match='200'):compute(con,sql)
        else:
            result,source=compute(con,sql)
            assert len(result['data'])==199
            assert len(result['comparison']['excluded_categories'])==1
            replay(result,source)


def test_large_population_and_decimal_projection_warning():
    with duckdb.connect() as con:
        result,_=compute(con,"SELECT 'all' g,1::DECIMAL(20,5) a,3::DECIMAL(20,5) b FROM range(1000000)")
        assert result['data'][0]['count']==1000000
        assert result['data'][0]['value']==1
        assert result['data'][0]['secondary']==3
        assert result['comparison']['projection_warning']


def test_both_entrypoints_and_http_selection(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'dumbbell.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'g':[None,None,'(결측)'],'a':[1.,None,3.],'b':[4.,5.,1.]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('dumbbell.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='dumbbell',x='g',y='a',secondary_y='b',aggregation='mean')
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        for row,choice in zip(result['data'],result['selections']):
            filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':choice['conditions']})
            assert filtered.status_code==200,filtered.text
            assert filtered.json()['source_rows']==row['count']+row['excluded_rows']
