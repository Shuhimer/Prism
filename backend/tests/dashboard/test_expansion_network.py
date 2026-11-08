"""Native graph identity, complete topology, stable weights and selection replay."""
import json
from decimal import Decimal

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.network import run


def compute(con, sql, weighted=False):
    columns=dict((r[0],r[1]) for r in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall())
    config=ChartConfig.model_construct(kind='network',x='a',group='b',y='w' if weighted else '',aggregation='sum' if weighted else 'count')
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'network','source_rows':n,'total_rows':n,'note':''}),source


def replay(result,source):
    assert result['data']==result['edges']
    for edge,choice in zip(result['data'],result['selections']):
        assert [c['column'] for c in choice['conditions']]==['a','b']
        where=engine.where([CrossFilter(**c) for c in choice['conditions']],source.columns)
        assert source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]==edge['count']
    json.dumps(result,allow_nan=False)


def test_cycles_loops_duplicates_and_zero_weight():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES ('A','B',2.),('A','B',3.),('B','A',0.),('A','A',4.),('','A',1.)) t(a,b,w)",True)
        assert len(r['nodes'])==3 and len(r['data'])==4
        assert sum(e['count'] for e in r['data'])==5
        assert sum(e['self_loop'] for e in r['data'])==1
        assert sum(e['reciprocal'] for e in r['data'])==2
        assert any(e['value']==0 for e in r['data'])
        assert sorted(e['value'] for e in r['data'])==[0,1,4,5]
        replay(r,s)


def test_typed_identity_and_exact_large_numeric_keys():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES (1::HUGEINT,'1'),(9007199254740993::HUGEINT,'true')) t(a,b)")
        assert len(r['nodes'])==4
        assert {'number','string'}=={n['type'] for n in r['nodes']}
        replay(r,s)
        r,_=compute(con,"SELECT true a,'true' b")
        assert len(r['nodes'])==2
        r,s=compute(con,"SELECT 1::INTEGER a,1.000::DECIMAL(10,3) b")
        assert len(r['nodes'])==1 and r['data'][0]['self_loop']
        replay(r,s)
        # Shortest FLOAT/DOUBLE VARCHAR text can collide despite native !=.
        r,s=compute(con,'SELECT 1e-7::FLOAT a,1e-7::DOUBLE b')
        assert len(r['nodes'])==2 and not r['data'][0]['self_loop']
        replay(r,s)


def test_float_signed_zero_and_exponent_native_membership():
    with duckdb.connect() as con:
        for weighted in [False,True]:
            r,s=compute(con,"SELECT * FROM (VALUES (-0.0::DOUBLE,1e-7::DOUBLE,1.),(0.0::DOUBLE,1e-7::DOUBLE,2.)) t(a,b,w)",weighted)
            assert len(r['data'])==1 and r['data'][0]['count']==2
            assert r['data'][0]['value']==(3 if weighted else 2)
            assert set(r['selections'][0]['conditions'][0]['values'])=={'0.0','-0.0'}
            replay(r,s)


def test_per_edge_scale_and_native_decimal_weights():
    with duckdb.connect() as con:
        r,s=compute(con,"SELECT * FROM (VALUES ('A','B',1.7e308::DOUBLE),('A','B',1.7e308::DOUBLE),('C','D',1e-320::DOUBLE)) t(a,b,w)",True)
        big=next(e for e in r['data'] if e['count']==2)
        tiny=next(e for e in r['data'] if e['count']==1)
        assert big['value'] is None and big['value_status']=='overflow'
        assert Decimal(big['value_text'])>Decimal('3.39e308')
        assert tiny['value']>0 and Decimal(tiny['value_text'])>0
        assert all(0<=e['width_ratio']<=1 for e in r['data'])
        replay(r,s)
        r,_=compute(con,"SELECT * FROM (VALUES ('A','B',99999999999999999999.000000000000000001::DECIMAL(38,18)),('A','B',0.000000000000000001::DECIMAL(38,18))) t(a,b,w)",True)
        assert Decimal(r['data'][0]['value_text'])==Decimal('99999999999999999999.000000000000000002')


@pytest.mark.parametrize('sql,weighted',[("SELECT NULL::VARCHAR a,'b' b",False),("SELECT 'a' a, 'b' b,-1. w",True),("SELECT 'a' a, 'b' b,NULL::DOUBLE w",True),("SELECT 'a' a, 'b' b,'Infinity'::DOUBLE w",True),("SELECT 'NaN'::DOUBLE a,1. b",False)])
def test_invalid_values_are_errors(sql,weighted):
    with duckdb.connect() as con:
        with pytest.raises(HTTPException):compute(con,sql,weighted)


def test_full_caps_and_late_uniqueness():
    with duckdb.connect() as con:
        r,s=compute(con,'SELECT i%100 a,i%100 b FROM range(1000000) t(i)')
        assert len(r['nodes'])==100 and sum(e['count'] for e in r['data'])==1000000
        replay(r,s)
        r,_=compute(con,'SELECT i//100 a,i%100 b FROM range(1000) t(i)')
        assert len(r['data'])==1000
        with pytest.raises(HTTPException,match='1000'):compute(con,'SELECT i//100 a,i%100 b FROM range(1001) t(i)')
        with pytest.raises(HTTPException,match='100 nodes'):compute(con,'SELECT i a,i b FROM range(101) t(i)')
        with pytest.raises(HTTPException,match='100 nodes'):compute(con,'SELECT 0 a,0 b FROM range(10001) UNION ALL SELECT 101+i,101+i FROM range(101) t(i)')


def test_prefix_proof_rejects_before_full_grouping(monkeypatch):
    queries=[]
    original=Source.rows
    def record(self,query):
        queries.append(query)
        return original(self,query)
    monkeypatch.setattr(Source,'rows',record)
    with duckdb.connect() as con:
        with pytest.raises(HTTPException,match='100 nodes'):
            compute(con,'SELECT i a,i b FROM range(1000000) t(i)')
    assert len(queries)==1
    assert 'LIMIT 10000' in queries[0] and 'LIMIT 1001' in queries[0]


def test_actual_http_both_engines_and_float_edge_replay(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    from app.cluster.shared_boards import selectable_columns
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'network.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'a':[-0.0,0.0,1e-7,1e-7],'b':[1e-7,1e-7,0.0,1e-7],'w':[1.,2.,0.,4.]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('network.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        for weighted in [False,True]:
            config=ChartConfig(kind='network',x='a',group='b',y='w' if weighted else '')
            result=sql_charts.prepare(identifier,config)
            assert result==polars_charts.prepare(identifier,config)
            assert config.aggregation==result['network']['aggregation']==('sum' if weighted else 'count')
            assert selectable_columns([{'id':'graph','datasetId':identifier,'config':config.model_dump()}],identifier,
                                      {'a':'DOUBLE','b':'DOUBLE','w':'DOUBLE'})=={'a':{'in'},'b':{'in'}}
            response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
            assert response.status_code==200,response.text
            for edge,choice in zip(result['data'],result['selections']):
                filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':choice['conditions']})
                assert filtered.status_code==200,filtered.text
                assert filtered.json()['source_rows']==edge['count']
                bar=ChartConfig(kind='bar',x='a',y='w',aggregation='count',cross_filters=choice['conditions'])
                sql_bar=sql_charts.prepare(identifier,bar)
                polars_bar=polars_charts.prepare(identifier,bar)
                assert sql_bar['source_rows']==polars_bar['source_rows']==edge['count']
                # Existing bar formatters spell exponent labels differently;
                # replay must retain the same native category/count semantics.
                assert [(Decimal(r['label']),r['value']) for r in sql_bar['data']]==[(Decimal(r['label']),r['value']) for r in polars_bar['data']]


def test_reverse_polars_bar_minted_float_selection_to_network(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'network-reverse.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'a':[1e-7,1e-7,2e-7],'b':['x','x','y']}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('reverse.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        producer=polars_charts.prepare(identifier,ChartConfig(kind='bar',x='a',y='a',aggregation='count'))
        index=next(i for i,row in enumerate(producer['data']) if Decimal(row['label'])==Decimal('1e-7'))
        conditions=producer['selections'][index]['conditions']
        assert conditions[0]['values']==['1e-07']
        config=ChartConfig(kind='network',x='a',group='b',cross_filters=conditions)
        sql_result=sql_charts.prepare(identifier,config)
        assert sql_result==polars_charts.prepare(identifier,config)
        assert sql_result['source_rows']==2 and sql_result['data'][0]['count']==2
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        assert response.json()['source_rows']==2
