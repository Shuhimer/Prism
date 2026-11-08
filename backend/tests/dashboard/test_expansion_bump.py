"""Native aggregate rank, missing-period and predicate contracts."""
from decimal import Decimal
import json

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.bump import run


def compute(con,sql,*,aggregation='sum',rank_order='high',time_unit='raw',time_zone='UTC'):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config=ChartConfig.model_construct(kind='bump',x='t',group='g',y='v',aggregation=aggregation,time_unit=time_unit,time_zone=time_zone).model_copy(update={'rank_order':rank_order})
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'bump','source_rows':n,'total_rows':n,'engine':'duckdb','note':''}),source


def replay(result,source):
    assert len(result['data'])==len(result['selections'])
    for row,choice in zip(result['data'],result['selections']):
        assert [item['column'] for item in choice['conditions']]==['t','g']
        where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
        n=source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]
        assert n==row['source_count']
    json.dumps(result,allow_nan=False)


@pytest.mark.parametrize('order',['high','low'])
def test_competition_ties_gaps_and_full_raw_pair_selection(order):
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES (1,'a',10),(1,'b',10),(1,'c',5),(2,'a',7),(2,'c',9),(1,'a',NULL)) q(t,g,v)"
        result,source=compute(con,sql,rank_order=order)
        ranks={(row['label'],row['entity_value']):row['rank'] for row in result['data']}
        assert [ranks[('1',g)] for g in ('a','b','c')]==([1,1,3] if order=='high' else [2,2,1])
        assert ranks[('2','b')] is None
        first=next(row for row in result['data'] if row['label']=='1' and row['entity_value']=='a')
        assert first['count']==1 and first['excluded_rows']==1 and first['source_count']==2
        assert first['tie_count']==2 and first['participant_count']==3
        assert len(result['data'])==6
        replay(result,source)


def test_numeric_order_null_and_literal_entities():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES (10,NULL,3),(1,'(결측)',4),(2,'',5),(1,NULL,6)) q(t,g,v)"
        result,source=compute(con,sql)
        assert [item['label'] for item in result['bump']['periods']]==['1','2','10']
        assert {row['group'] for row in result['data']}=={'(결측)','"(결측)"','""'}
        assert len(result['data'])==9
        replay(result,source)


@pytest.mark.parametrize('aggregation',['sum','mean','min','max','median'])
def test_native_integer_and_decimal_ranks_before_display_rounding(aggregation):
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES (1,'a',9007199254740993::HUGEINT),(1,'b',9007199254740992::HUGEINT)) q(t,g,v)"
        result,source=compute(con,sql,aggregation=aggregation)
        points={row['entity_value']:row for row in result['data']}
        assert points['a']['rank']==1 and points['b']['rank']==2
        assert points['a']['value']==points['b']['value']
        assert Decimal(points['a']['value_text'])>Decimal(points['b']['value_text'])
        replay(result,source)
        decimal_sql="SELECT * FROM (VALUES (1,'a',1.000000000000000002::DECIMAL(38,18)),(1,'b',1.000000000000000001::DECIMAL(38,18))) q(t,g,v)"
        decimal,_=compute(con,decimal_sql,aggregation=aggregation)
        assert {row['entity_value']:row['rank'] for row in decimal['data']}=={'a':1,'b':2}


def test_big_integer_sum_beyond_hugeint_and_float_overflow_status():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES(1,'a',170141183460469231731687303715884105727::HUGEINT),(1,'a',170141183460469231731687303715884105727::HUGEINT),(1,'b',170141183460469231731687303715884105727::HUGEINT)) q(t,g,v)"
        result,_=compute(con,sql)
        first=next(row for row in result['data'] if row['entity_value']=='a')
        assert first['value_text']=='340282366920938463463374607431768211454'
        assert first['rank']==1
        floating,_=compute(con,"SELECT * FROM (VALUES(1,'a',1.7e308::DOUBLE),(1,'a',1.7e308::DOUBLE),(1,'b',1e308::DOUBLE)) q(t,g,v)")
        top=next(row for row in floating['data'] if row['entity_value']=='a')
        assert top['rank']==1 and top['value'] is None and top['value_status']=='overflow'
        assert Decimal(top['value_text']).is_finite()


@pytest.mark.parametrize('entities,periods,valid',[(20,500,True),(21,1,False),(1,501,False)])
def test_exact_caps_no_hidden_subset(entities,periods,valid):
    with duckdb.connect() as con:
        sql=f'SELECT p::INTEGER t,g::VARCHAR g,(p+g)::INTEGER v FROM range({periods}) q(p) CROSS JOIN range({entities}) r(g)'
        if valid:
            result,_=compute(con,sql)
            assert len(result['data'])==10000
            assert result['bump']['period_count']==500 and result['bump']['entity_count']==20
            assert result['bump']['display_policy']=='all_bounded_periods'
        else:
            with pytest.raises(HTTPException,match='20|500'):
                compute(con,sql)


def test_numeric_period_projection_collision_rejected():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES(9007199254740992::HUGEINT,'a',1),(9007199254740993::HUGEINT,'a',2)) q(t,g,v)"
        with pytest.raises(HTTPException,match='ollision|precision'):
            compute(con,sql)


def test_million_source_rows_bounded_aggregates():
    with duckdb.connect() as con:
        result,_=compute(con,'SELECT i%500 t,((i//500)%20)::VARCHAR g,(i%10007)::INTEGER v FROM range(1000000) q(i)')
        assert len(result['data'])==10000
        assert sum(row['count'] for row in result['data'])==1000000
        assert result['bump']['eligible_rows']==1000000


def test_actual_time_bucket_routes_and_engine_parity(tmp_path,monkeypatch):
    import io
    from datetime import datetime,timezone
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'bump.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'t':[datetime(2025,11,2,h,30,tzinfo=timezone.utc) for h in [5,6,5,6]],'g':['a','a','b','b'],'v':[1,4,3,2]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('bump.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='bump',x='t',group='g',y='v',aggregation='sum',time_unit='hour',time_zone='America/New_York',rank_order='high')
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        from app.cluster.shared_boards import selectable_columns
        grants=selectable_columns([{'id':'rank','datasetId':identifier,'config':config.model_dump()}],identifier,
                                  {'t':'TIMESTAMP WITH TIME ZONE','g':'VARCHAR','v':'BIGINT'})
        assert grants=={'t':{'range'},'g':{'in'}}
        assert result['bump']['period_count']==2
        assert result['time_zone']=='America/New_York'
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':result['selections'][0]['conditions']})
        assert filtered.status_code==200,filtered.text
        assert filtered.json()['source_rows']==result['data'][0]['source_count']


def test_numeric_signed_zero_is_one_native_period_and_extremes_are_scaled():
    with duckdb.connect() as con:
        result,source=compute(con,"SELECT * FROM (VALUES(-0.0::DOUBLE,'a',1),(0.0::DOUBLE,'a',2)) q(t,g,v)")
        assert result['bump']['period_count']==1
        assert result['data'][0]['count']==2
        replay(result,source)
        extreme,source=compute(con,"SELECT * FROM (VALUES(-1.7e308::DOUBLE,'a',1),(1.7e308::DOUBLE,'a',2)) q(t,g,v)")
        assert extreme['bump']['x_coordinate_scale']>1e100
        assert [row['x'] for row in extreme['data']]==[-1,1]
        replay(extreme,source)


@pytest.mark.parametrize('aggregation',['mean','median'])
def test_native_fractional_aggregates_rank_when_display_values_tie(aggregation):
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES(1,'a',9007199254740992::HUGEINT),(1,'a',9007199254740993::HUGEINT),(1,'a',9007199254740993::HUGEINT),(1,'b',9007199254740992::HUGEINT),(1,'b',9007199254740993::HUGEINT)) q(t,g,v)"
        result,_=compute(con,sql,aggregation=aggregation)
        points={row['entity_value']:row for row in result['data']}
        assert points['a']['value']==points['b']['value']
        assert Decimal(points['a']['value_text'])>Decimal(points['b']['value_text'])
        assert points['a']['rank']==1 and points['b']['rank']==2


def test_count_uses_finite_measurements_and_retains_raw_selection_scope():
    with duckdb.connect() as con:
        result,source=compute(con,"SELECT * FROM (VALUES(1,'a',1.0),(1,'a',2.0),(1,'a',NULL),(1,'b',3.0)) q(t,g,v)",aggregation='count')
        points={row['entity_value']:row for row in result['data']}
        assert points['a']['value']==2 and points['a']['rank']==1
        assert points['a']['source_count']==3 and points['a']['excluded_rows']==1
        replay(result,source)
