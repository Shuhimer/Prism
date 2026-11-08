"""Independent agreement moments, derived-unit and pair-selection contracts."""
from decimal import Decimal,localcontext
import json
import math

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.agreement import run


def compute(con,sql,*,point_mode='sample',max_points=5000):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config=ChartConfig.model_construct(kind='bland_altman',x='a',y='b',point_mode=point_mode,max_points=max_points)
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'bland_altman','source_rows':n,'total_rows':n,'engine':'duckdb','note':''}),source


def reference(pairs):
    with localcontext() as context:
        context.prec=750
        diffs=[Decimal.from_float(b)-Decimal.from_float(a) for a,b in pairs]
        bias=sum(diffs)/len(diffs)
        sd=(sum((d-bias)**2 for d in diffs)/(len(diffs)-1)).sqrt()
        return bias,sd,bias-Decimal('1.96')*sd,bias+Decimal('1.96')*sd


def assert_reference(result,pairs):
    meta=result['agreement']
    expected=reference(pairs)
    for key,value in zip(('bias','sd','lower','upper'),expected):
        if abs(value)>Decimal.from_float(float.fromhex('0x1.fffffffffffffp+1023')):
            assert meta[key] is None
            assert meta['numeric_statuses'][key]=='overflow'
        else:
            assert meta[key]==pytest.approx(float(value),rel=2e-12,abs=0)
        assert Decimal(meta[key+'_text'])==pytest.approx(value,rel=Decimal('2e-11'),abs=Decimal('1e-330'))
    for row in result['data']:
        assert math.isfinite(row['x']) and math.isfinite(row['y'])
    json.dumps(result,allow_nan=False)


def test_reference_complete_pairs_and_original_pair_selection():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(a DOUBLE,b DOUBLE)')
        pairs=[(10.,12.),(12.,13.),(14.,13.),(16.,18.),(10.,12.)]
        con.executemany('INSERT INTO t VALUES (?,?)',pairs+[(None,2.),(3.,float('inf'))])
        result,source=compute(con,'SELECT * FROM t',point_mode='full')
        assert result['agreement']['valid_rows']==5
        assert result['agreement']['excluded_rows']==2
        assert result['agreement']['selection_scope']=='all_matching_projected_pairs'
        assert result['agreement']['derived_brush'] is False
        assert_reference(result,pairs)
        for row,choice in zip(result['data'],result['selections']):
            assert [item['column'] for item in choice['conditions']]==['a','b']
            where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
            count=con.execute(f'SELECT count(*) FROM t WHERE {where}').fetchone()[0]
            assert count==pairs.count((row['a'],row['b']))
            assert row['mean']==pytest.approx((row['a']+row['b'])/2)
            assert row['difference']==row['b']-row['a']


@pytest.mark.parametrize('pairs',[
    [(1e150,1e150+1e140),(2e150,2e150+3e140),(3e150,3e150-1e140)],
    [(0.,1e200),(0.,-1e200)],
    [(-1.7e308,1.7e308),(1.7e308,-1.7e308)],
    [(5e-324,5e-324),(5e-324,5e-324)],
    [(1.,3.),(2.,4.),(3.,5.)],
])
def test_engineering_extremes_and_constant_differences(pairs):
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(a DOUBLE,b DOUBLE)')
        con.executemany('INSERT INTO t VALUES (?,?)',pairs)
        result,_=compute(con,'SELECT * FROM t',point_mode='full')
        assert_reference(result,pairs)
        assert result['agreement']['loa_multiplier']==1.96
        if pairs[0][0]==5e-324:
            assert result['data'][0]['mean']==5e-324
        if pairs[0][0]==-1.7e308:
            assert result['data'][0]['difference'] is None
            assert result['data'][0]['difference_status']=='overflow'
            assert Decimal(result['data'][0]['difference_text']).is_finite()
            with localcontext() as context:
                context.prec=750
                expected_difference=Decimal.from_float(pairs[0][1])-Decimal.from_float(pairs[0][0])
                assert Decimal(result['data'][0]['difference_text'])==pytest.approx(expected_difference,rel=Decimal('2e-11'))
            assert result['agreement']['y_coordinate_scale']>1e100


def test_display_changes_do_not_change_statistics_and_full_cap():
    with duckdb.connect() as con:
        sql='SELECT i::DOUBLE a,(i+(i%3))::DOUBLE b FROM range(20001) t(i)'
        first,_=compute(con,sql,max_points=7)
        again,_=compute(con,sql,max_points=7)
        larger,_=compute(con,sql,max_points=23)
        assert first['data']==again['data']
        assert len(first['data'])==7 and len(larger['data'])==23
        assert first['agreement']['valid_rows']==20001
        for key in ('bias','sd','lower','upper'):
            assert first['agreement'][key]==larger['agreement'][key]
        with pytest.raises(HTTPException,match='20000|20,000'):
            compute(con,sql,point_mode='full')
        full,_=compute(con,'SELECT i::DOUBLE a,(i+1)::DOUBLE b FROM range(20000) t(i)',point_mode='full')
        assert len(full['data'])==20000
        assert full['agreement']['sd']==0


def test_precision_warning_and_projected_tied_pair_selection():
    with duckdb.connect() as con:
        sql='SELECT * FROM (VALUES (9007199254740992::HUGEINT,9007199254740994::HUGEINT),(9007199254740993::HUGEINT,9007199254740994::HUGEINT)) t(a,b)'
        result,source=compute(con,sql,point_mode='full')
        assert result['agreement']['projection_warning']
        for choice in result['selections']:
            where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0]==2


def test_minimum_pairs():
    with duckdb.connect() as con:
        with pytest.raises(HTTPException,match='2|two'):
            compute(con,'SELECT 1.0 a,2.0 b')


def test_actual_routes_and_both_entrypoints(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'agreement.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'a':[10.,10.,12.,None],'b':[12.,12.,15.,1.]}).write_parquet(stream)
    with TestClient(app) as client:
        upload=client.post('/api/datasets',files={'file':('agreement.parquet',stream.getvalue())})
        assert upload.status_code==200,upload.text
        identifier=upload.json()['id']
        config=ChartConfig(kind='bland_altman',x='a',y='b',point_mode='full')
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        choice=next(choice for row,choice in zip(result['data'],result['selections']) if row['a']==10)
        filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':choice['conditions']})
        assert filtered.status_code==200,filtered.text
        assert filtered.json()['source_rows']==2
        assert filtered.json()['agreement']['sd']==0


def test_conditional_underflow_residue_restores_bias_without_normal_path_query(monkeypatch):
    queries=[]
    original_rows=Source.rows
    def record_rows(source,query):
        queries.append(query)
        return original_rows(source,query)
    monkeypatch.setattr(Source,'rows',record_rows)
    pairs=[(0.,1e308),(0.,-1e308),(0.,1e-300)]
    with duckdb.connect() as con:
        sql='SELECT * FROM (VALUES(0::DOUBLE,1e308::DOUBLE),(0::DOUBLE,-1e308::DOUBLE),(0::DOUBLE,1e-300::DOUBLE)) t(a,b)'
        result,_=compute(con,sql,point_mode='full')
        expected_bias=float(reference(pairs)[0])
        assert result['agreement']['bias']==pytest.approx(expected_bias,rel=2e-12,abs=0)
        assert_reference(result,pairs)
        assert result['agreement']['precision_limited_rows']==1
        assert result['agreement']['numeric_precision_warning']
        assert sum('fsum(d)' in query.lower() for query in queries)==1
        queries.clear()
        compute(con,'SELECT * FROM (VALUES(0.0,1.0),(0.0,2.0)) t(a,b)',point_mode='full')
        assert not any('fsum(d)' in query.lower() for query in queries)
