"""Independent NULL truth tables and full-source missingness aggregation."""
from types import SimpleNamespace
import json

import duckdb
import pytest
from fastapi import HTTPException
from app.charts import ChartConfig
from app.features.visualization.source import Source
from app.features.visualization.missingness import run


def compute(con,sql,dimensions,view='patterns'):
    columns=dict((r[0],r[1]) for r in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall())
    c=SimpleNamespace(**{**ChartConfig().model_dump(),'kind':'missingness','dimensions':dimensions,'missingness_view':view})
    source=Source(con,sql,columns,c)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'missingness','source_rows':n,'total_rows':n,'note':''})


def test_null_patterns_are_not_nonfinite_or_blank_patterns():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(a DOUBLE,b VARCHAR,c BOOLEAN)')
        rows=[(1.,'',True),(None,'x',False),(1.,None,None),(None,None,None),(float('nan'),'x',True),(float('inf'),'x',True),(-float('inf'),'x',True)]
        con.executemany('INSERT INTO t VALUES (?,?,?)',rows)
        r=compute(con,'SELECT * FROM t',['a','b','c'])
        expected={}
        for row in rows:
            mask=sum((value is None)<<i for i,value in enumerate(row))
            expected[mask]=expected.get(mask,0)+1
        assert {p['mask']:p['count'] for p in r['missingness']['patterns']}==expected
        m=r['missingness']
        assert m['source_rows']==7 and m['all_observed_rows']==4 and m['finite_numeric_complete_rows']==1
        assert m['marginals'][0]=={'column':'a','null_count':2,'observed_count':5,'nan_count':1,'positive_infinity_count':1,'negative_infinity_count':1,'finite_complete_count':2}
        pair=next(p for p in m['pairs'] if p['row']=='a' and p['column']=='b')
        assert (pair['co_missing_count'],pair['pairwise_observed_count'],pair['pairwise_complete_count'])==(1,4,1)
        assert r['selections']==[]
        json.dumps(r,allow_nan=False)


def test_all_256_patterns_retained_with_exact_display_omissions():
    with duckdb.connect() as con:
        names=[f'c{i}' for i in range(8)]
        sql='SELECT '+','.join(f'CASE WHEN i&{1<<k}>0 THEN NULL ELSE 1 END AS {name}' for k,name in enumerate(names))+' FROM range(256) t(i)'
        r=compute(con,sql,names)
        m=r['missingness']
        assert len(m['patterns'])==256 and sum(p['count'] for p in m['patterns'])==256
        assert len(r['data'])==30 and m['omitted_pattern_count']==226 and m['omitted_row_count']==226
        assert m['all_observed_rows']==m['all_missing_rows']==1
        assert [p['mask'] for p in r['data']]==list(range(30))


def test_pairwise_twenty_columns_and_filtered_scope():
    with duckdb.connect() as con:
        names=[f'c{i}' for i in range(20)]
        sql='SELECT '+','.join(f'CASE WHEN i%{k+2}=0 THEN NULL ELSE i END AS {name}' for k,name in enumerate(names))+' FROM range(1000) t(i) WHERE i<100'
        r=compute(con,sql,names,'co_missing')
        assert len(r['data'])==400 and r['missingness']['source_rows']==100
        for p in r['data']:
            a,b=names.index(p['row'])+2,names.index(p['column'])+2
            assert p['co_missing_count']==sum(i%a==0 and i%b==0 for i in range(100))
            assert p['pairwise_complete_count']==sum(i%a!=0 and i%b!=0 for i in range(100))
        assert r['missingness']['patterns']==[] and r['selections']==[]


def test_empty_source_and_role_limits():
    with duckdb.connect() as con:
        sql='SELECT 1 a,NULL::VARCHAR b WHERE false'
        r=compute(con,sql,['a','b'])
        assert r['missingness']['source_rows']==0 and r['data']==[]
        assert all(p['fraction'] is None for p in r['missingness']['pairs'])
        with pytest.raises(HTTPException):compute(con,'SELECT 1 a',['a'])
        with pytest.raises(HTTPException):compute(con,'SELECT 1 a,2 b',['a','a'])
        with pytest.raises(HTTPException):compute(con,'SELECT 1 a,2 b',['a','b'],'other')
        names=[f'c{i}' for i in range(9)]
        with pytest.raises(HTTPException):compute(con,'SELECT '+','.join(f'1 {n}' for n in names),names)


def test_million_rows_are_not_preview_counts():
    with duckdb.connect() as con:
        r=compute(con,'SELECT CASE WHEN i%2=0 THEN NULL ELSE i END a,CASE WHEN i%3=0 THEN NULL ELSE i END b FROM range(1000000) t(i)',['a','b'])
        assert r['missingness']['source_rows']==1000000
        assert sum(p['count'] for p in r['missingness']['patterns'])==1000000
        assert r['missingness']['marginals'][0]['null_count']==500000


@pytest.mark.parametrize('names',[['mask','n'],['m0','f0'],['nan0','pos0']])
def test_native_column_names_cannot_capture_mask_alias(names):
    with duckdb.connect() as con:
        r=compute(con,f"SELECT * FROM (VALUES(NULL::INTEGER,'a'),(1,NULL)) t({','.join(names)})",names)
        assert {p['mask']:p['count'] for p in r['missingness']['patterns']}=={1:1,2:1}


def test_actual_api_both_views_filters_allmissing_and_no_permissions(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    from app.cluster.shared_boards import selectable_columns
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'missingness.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'a':[1.,None,1.,None,float('nan'),float('inf'),-float('inf')],
                  'b':['','x',None,None,'x','x','x'],'c':[True,False,None,None,True,True,True],
                  'all_missing':pl.Series([None]*7,dtype=pl.String)}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('missingness.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        for view in ['patterns','co_missing']:
            config=ChartConfig(kind='missingness',dimensions=['a','b','c'],missingness_view=view)
            r=sql_charts.prepare(identifier,config)
            assert r==polars_charts.prepare(identifier,config)
            assert r['missingness']['source_rows']==7 and r['missingness']['marginals'][0]['nan_count']==1
            assert r['selections']==[]
            assert selectable_columns([{'id':'missing','datasetId':identifier,'config':config.model_dump()}],identifier,
                                      {'a':'DOUBLE','b':'VARCHAR','c':'BOOLEAN'})=={}
            response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
            assert response.status_code==200,response.text
            filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':[{'column':'b','operator':'in','values':['x']}]})
            assert filtered.status_code==200,filtered.text
            assert filtered.json()['missingness']['source_rows']==4
            empty=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':[{'column':'b','operator':'in','values':['absent']}]})
            assert empty.status_code==200,empty.text
            assert empty.json()['missingness']['source_rows']==0
            assert all(p['fraction'] is None for p in empty.json()['missingness']['pairs'])
        allmissing=sql_charts.prepare(identifier,ChartConfig(kind='missingness',dimensions=['all_missing','b']))
        assert allmissing['missingness']['marginals'][0]['null_count']==7
