"""Full native ranks/quartiles, deterministic display and native tied selections."""
import json
import math
from decimal import Decimal

import duckdb
import pytest
from fastapi import HTTPException
from scipy.stats import norm

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.normal_qq import run, normal_quantile


def compute(con,sql,maximum=5000,group='g'):
    columns=dict((r[0],r[1]) for r in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall())
    c=ChartConfig.model_construct(kind='qq',y='v',group=group,max_points=maximum)
    source=Source(con,sql,columns,c)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'qq','source_rows':n,'total_rows':n,'note':''}),source


def replay(r,s):
    for row,choice in zip(r['data'],r['selections']):
        assert [c['column'] for c in choice['conditions']]==['v']+(['g'] if s.config.group else [])
        where=engine.where([CrossFilter(**c) for c in choice['conditions']],s.columns)
        assert s.connection.execute(f'SELECT count(*) FROM ({s.sql}) WHERE {where}').fetchone()[0]==row['tie_count']
    json.dumps(r,allow_nan=False)


def test_full_reference_hazen_and_thinning_invariance():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES (0.,'a'),(1.,'a'),(2.,'a'),(9.,'a'),(10.,'a'),(NULL,'a')) t(v,g)"
        r,s=compute(con,sql)
        thin,_=compute(con,sql,2)
        assert r['qq']['valid_rows']==5 and r['qq']['excluded_rows']==1
        assert [row['rank'] for row in thin['data']]==[1,5]
        assert r['qq']['reference_segments']==thin['qq']['reference_segments']
        line=r['qq']['reference_segments'][0]
        assert Decimal(line['q1_text'])==1 and Decimal(line['q3_text'])==9
        assert line['slope']==pytest.approx(8/(norm.ppf(.75)-norm.ppf(.25)))
        for row in r['data']:
            assert row['x']==pytest.approx(norm.ppf((row['rank']-.5)/5))
        replay(r,s)


def test_native_large_values_ties_null_and_literal_group():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES(9007199254740992::HUGEINT,NULL::VARCHAR),(9007199254740993::HUGEINT,NULL::VARCHAR),(9007199254740993::HUGEINT,NULL::VARCHAR),(1,'(결측)'),(2,'')) t(v,g)"
        r,s=compute(con,sql)
        nullrows=[row for row in r['data'] if row['group'] is None]
        assert [row['observed_text'] for row in nullrows]==['9007199254740992','9007199254740993','9007199254740993']
        assert [row['tie_count'] for row in nullrows]==[1,2,2]
        assert len({g['label'] for g in r['qq']['groups']})==3
        replay(r,s)


def test_constant_singleton_and_signed_zero():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES(-0.0::DOUBLE,'zero'),(0.0::DOUBLE,'zero'),(7.,'single'),(3.,'constant'),(3.,'constant')) t(v,g)")
        statuses={g['group']:g['status'] for g in r['qq']['groups']}
        assert statuses=={'zero':'constant','single':'singleton','constant':'constant'}
        assert {x['group'] for x in r['qq']['reference_segments']}=={'zero','constant'}
        assert all(x['slope']==0 for x in r['qq']['reference_segments'])
        zero=next(c for row,c in zip(r['data'],r['selections']) if row['group']=='zero')
        assert set(zero['conditions'][0]['values'])=={'0.0','-0.0'}
        replay(r,s)


@pytest.mark.parametrize('values',["(-1.7e308::DOUBLE),(0.),(1.7e308::DOUBLE)","(-1.7e308::DOUBLE),(-1.7e308::DOUBLE),(1.7e308::DOUBLE),(1.7e308::DOUBLE)","(1e-320::DOUBLE),(2e-320::DOUBLE),(3e-320::DOUBLE)","(1.000000000000000001::DECIMAL(38,18)),(1.000000000000000002::DECIMAL(38,18))"])
def test_engineering_extremes_and_native_precision(values):
    with duckdb.connect() as con:
        r,s=compute(con,f'SELECT v FROM (VALUES{values}) t(v)',group='')
        assert all(math.isfinite(row['x']) and math.isfinite(row['y']) for row in r['data'])
        assert all(math.isfinite(line[k]) for line in r['qq']['reference_segments'] for k in ['x0','x1','y0','y1'])
        if len(r['data'])==4:
            line=r['qq']['reference_segments'][0]
            assert line['slope'] is None and line['slope_status']=='overflow'
            assert Decimal(line['slope_text'])>Decimal('1.7e308')
        replay(r,s)


def test_mixed_scales_preserve_truthful_coordinate_underflow_status():
    with duckdb.connect() as con:
        r,s=compute(con,'SELECT v FROM (VALUES(1e308::DOUBLE),(1e-320::DOUBLE),(0.)) t(v)',group='')
        tiny=next(row for row in r['data'] if Decimal(row['observed_text'])==Decimal('1e-320'))
        assert tiny['observed']>0 and tiny['observed_status']=='finite'
        assert tiny['y']==0 and tiny['coordinate_status']=='underflow'
        assert r['qq']['coordinate_limited_rows']==1
        replay(r,s)


def test_group_caps_tail_budget_and_full_million_counts():
    with duckdb.connect() as con:
        r,_=compute(con,'SELECT i::DOUBLE v,i%12 g FROM range(1000000) t(i)',120)
        assert r['qq']['valid_rows']==1000000 and len(r['data'])==120
        for g in r['qq']['groups']:
            ranks=[row['rank'] for row in r['data'] if row['group']==g['group']]
            assert min(ranks)==1 and max(ranks)==g['valid_rows']
        with pytest.raises(HTTPException,match='12'):compute(con,'SELECT i v,i g FROM range(13) t(i)')
        with pytest.raises(HTTPException,match='tail|budget'):compute(con,'SELECT i v,i%2 g FROM range(10) t(i)',3)
        with pytest.raises(HTTPException,match='finite'):compute(con,"SELECT 'Infinity'::DOUBLE v",group='')


def test_upper_tail_computation_does_not_round_to_one():
    assert math.isfinite(normal_quantile(10**18,10**18))
    assert normal_quantile(1,10**18)==pytest.approx(-normal_quantile(10**18,10**18))


def test_type7_interpolation_preserves_bounded_decimal_fractions():
    with duckdb.connect() as con:
        r,_=compute(con,"SELECT v FROM (VALUES(1.000000000000000001::DECIMAL(38,18)),(1.000000000000000002::DECIMAL(38,18)),(1.000000000000000003::DECIMAL(38,18)),(1.000000000000000004::DECIMAL(38,18))) t(v)",group='')
        line=r['qq']['reference_segments'][0]
        assert Decimal(line['q1_text'])==Decimal('1.00000000000000000175')
        assert Decimal(line['q3_text'])==Decimal('1.00000000000000000325')


def test_nan_numeric_group_is_retained_with_native_engine_aliases():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES(1.,'NaN'::DOUBLE),(2.,'NaN'::DOUBLE),(3.,NULL::DOUBLE),(4.,'Infinity'::DOUBLE)) t(v,g)")
        assert r['qq']['valid_rows']==4 and len(r['qq']['groups'])==3
        index=next(i for i,row in enumerate(r['data']) if row['group']=='nan')
        assert r['selections'][index]['conditions'][1]['values']==['nan','NaN']
        replay(r,s)


def test_actual_api_both_engines_native_ties_groups_and_permissions(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts,execution
    from app.query_models import TableQuery
    from app.main import app
    from app.cluster.shared_boards import selectable_columns
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'qq.sqlite3')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    stream=io.BytesIO()
    pl.DataFrame({'v':[9007199254740992,9007199254740993,9007199254740993,0,0,7,8],
                  'g':[None,None,None,'zero','zero','one','(결측)']}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('qq.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='qq',y='v',group='g')
        r=sql_charts.prepare(identifier,config)
        assert r==polars_charts.prepare(identifier,config)
        assert len({g['group_key'] for g in r['qq']['groups']})==4
        assert len({g['label'] for g in r['qq']['groups']})==4
        assert r['qq']['derived_brush'] is False
        assert selectable_columns([{'id':'qq','datasetId':identifier,'config':config.model_dump()}],identifier,
                                  {'v':'BIGINT','g':'VARCHAR'})=={'v':{'in'},'g':{'in'}}
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        for row,choice in zip(r['data'],r['selections']):
            filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':choice['conditions']})
            assert filtered.status_code==200,filtered.text
            assert filtered.json()['source_rows']==row['tie_count']
            target=ChartConfig(kind='bar',x='g',y='v',aggregation='count',cross_filters=choice['conditions'])
            for prepare in [sql_charts.prepare,polars_charts.prepare]:
                assert prepare(identifier,target)['source_rows']==row['tie_count']
            table=execution.query(identifier,TableQuery(columns=['v','g'],filters=[CrossFilter(**c) for c in choice['conditions']]))
            assert table['engine']=='polars' and table['total_rows']==row['tie_count']


def test_actual_api_numeric_nan_group_selection_replays_to_polars(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts,execution
    from app.query_models import TableQuery
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'qq-nan.sqlite3')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    stream=io.BytesIO()
    pl.DataFrame({'v':[1.,2.,3.,4.],'g':[float('nan'),float('nan'),None,float('inf')]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('qq-nan.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='qq',y='v',group='g')
        r=sql_charts.prepare(identifier,config)
        assert r==polars_charts.prepare(identifier,config)
        assert r['qq']['valid_rows']==4
        for row,choice in zip(r['data'],r['selections']):
            target=ChartConfig(kind='bar',x='g',y='v',aggregation='count',cross_filters=choice['conditions'])
            assert sql_charts.prepare(identifier,target)['source_rows']==row['tie_count']
            assert polars_charts.prepare(identifier,target)['source_rows']==row['tie_count']
            assert execution.query(identifier,TableQuery(columns=['v','g'],filters=[CrossFilter(**c) for c in choice['conditions']]))['total_rows']==row['tie_count']
