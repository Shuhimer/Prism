"""Whole-source OHLC validation and latest-valid display window contracts."""
import json
import math
from datetime import date,datetime,timedelta,timezone

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.ohlc import run


def compute(con,sql,*,max_points=5000,**options):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config=ChartConfig.model_construct(kind='candlestick',x='t',y='o',secondary_y='c',lower='l',upper='h',max_points=max_points,**options)
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'candlestick','source_rows':n,'total_rows':n,'engine':'duckdb','note':''}),source


def replay(result,source):
    assert len(result['data'])==len(result['selections'])
    for row,choice in zip(result['data'],result['selections']):
        assert len(choice['conditions'])==1
        assert choice['conditions'][0]['column']=='t'
        where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
        assert source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]==1
        assert row['values']==[row['open'],row['close'],row['low'],row['high']]
    json.dumps(result,allow_nan=False)


def test_latest_valid_window_exclusion_reasons_and_directions():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(t TIMESTAMP,o DOUBLE,c DOUBLE,l DOUBLE,h DOUBLE)')
        origin=datetime(2025,1,1)
        rows=[(origin,2,3,1,4),(origin+timedelta(days=1),3,1,0,4),(origin+timedelta(days=2),2,2,2,2),(origin+timedelta(days=3),3,2,4,5),(origin+timedelta(days=4),None,3,1,4),(None,1,2,0,3),(origin+timedelta(days=5),1,float('inf'),0,4)]
        con.executemany('INSERT INTO t VALUES (?,?,?,?,?)',rows)
        result,source=compute(con,'SELECT * FROM t',max_points=2)
        meta=result['ohlc']
        assert (meta['source_rows'],meta['valid_rows'],meta['excluded_rows'],meta['displayed_rows'],meta['older_valid_rows'])==(7,3,4,2,1)
        assert meta['exclusions']=={'missing_time':1,'missing_or_nonfinite_prices':2,'invalid_envelope':1}
        assert [row['direction'] for row in result['data']]==['down','flat']
        assert result['data'][0]['x']==datetime(2025,1,2,tzinfo=timezone.utc).timestamp()*1000
        assert result['data'][-1]['x']==meta['window_end']
        all_rows,_=compute(con,'SELECT * FROM t',max_points=5000)
        assert all_rows['ohlc']['valid_rows']==meta['valid_rows']
        assert all_rows['data'][0]['direction']=='up'
        replay(result,source)


def test_duplicates_outside_window_and_projection_collisions():
    with duckdb.connect() as con:
        sql="SELECT TIMESTAMP '2025-01-01'+i*INTERVAL '1 day' t,1.0 o,2.0 c,0.0 l,3.0 h FROM range(10) q(i) UNION ALL SELECT TIMESTAMP '2025-01-01',NULL,2,0,3"
        with pytest.raises(HTTPException,match='uplicate|ollision'):
            compute(con,sql,max_points=1)
        sql="SELECT * FROM (VALUES (TIMESTAMP_NS '2025-01-01 00:00:00.000000001',1.,2.,0.,3.),(TIMESTAMP_NS '2025-01-01 00:00:00.000000002',1.,2.,0.,3.)) q(t,o,c,l,h)"
        with pytest.raises(HTTPException,match='uplicate|ollision'):
            compute(con,sql)


@pytest.mark.parametrize('count,window',[(1,1),(5001,5000),(20001,20000)])
def test_display_limits_preserve_full_source(count,window):
    with duckdb.connect() as con:
        sql=f"SELECT TIMESTAMP '2025-01-01'+i*INTERVAL '1 second' t,1.0 o,2.0 c,0.0 l,3.0 h FROM range({count}) q(i)"
        result,_=compute(con,sql,max_points=window)
        assert len(result['data'])==window
        assert result['ohlc']['valid_rows']==count
        assert result['ohlc']['older_valid_rows']==count-window
        assert all(a['x']<b['x'] for a,b in zip(result['data'],result['data'][1:]))
        assert result['ohlc']['window_start']==result['data'][0]['x']


def test_date_reused_price_roles_and_decimal_warning():
    with duckdb.connect() as con:
        sql="SELECT DATE '2025-01-01' t,42::DECIMAL(30,10) o"
        columns={'t':'DATE','o':'DECIMAL(30,10)'}
        config=ChartConfig.model_construct(kind='candlestick',x='t',y='o',secondary_y='o',lower='o',upper='o')
        source=Source(con,sql,columns,config)
        result=run(source,{'kind':'candlestick','source_rows':1,'total_rows':1,'note':''})
        assert result['data'][0]['direction']=='flat'
        assert result['ohlc']['projection_warning']
        assert result['ohlc']['time_zone']=='UTC'
        replay(result,source)
        decimal_sql="SELECT * FROM (VALUES (DATE '2025-01-01',1.000000000000000001::DECIMAL(38,18),1.000000000000000001::DECIMAL(38,18),1.000000000000000002::DECIMAL(38,18),2::DECIMAL(38,18)),(DATE '2025-01-02',1,1,0,2)) q(t,o,c,l,h)"
        precision,_=compute(con,decimal_sql)
        assert precision['ohlc']['valid_rows']==1
        assert precision['ohlc']['exclusions']['invalid_envelope']==1


def test_dst_microseconds_and_actual_entrypoints(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'ohlc.sqlite3')
    instants=[datetime(2025,11,2,5,30,0,123456,tzinfo=timezone.utc),datetime(2025,11,2,6,30,0,123456,tzinfo=timezone.utc)]
    stream=io.BytesIO()
    pl.DataFrame({'t':instants,'o':[1.,2.],'c':[2.,1.],'l':[0.,0.],'h':[3.,3.]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('ohlc.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='candlestick',x='t',y='o',secondary_y='c',lower='l',upper='h',time_zone='America/New_York',max_points=1)
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        assert result['ohlc']['time_zone']=='America/New_York'
        assert result['ohlc']['valid_rows']==2
        assert len(result['data'])==1
        assert result['data'][0]['x']==pytest.approx(instants[1].timestamp()*1000,abs=.001,rel=0)
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':result['selections'][0]['conditions']})
        assert filtered.status_code==200,filtered.text
        assert filtered.json()['source_rows']==1
        native_stream=io.BytesIO()
        pl.DataFrame({'t':[date(2025,1,1)],'o':[9007199254740992],'c':[9007199254740993],'l':[9007199254740991],'h':[9007199254740994]}).write_parquet(native_stream)
        native_upload=client.post('/api/datasets',files={'file':('native-ohlc.parquet',native_stream.getvalue())})
        assert native_upload.status_code==200,native_upload.text
        native_id=native_upload.json()['id']
        native=sql_charts.prepare(native_id,config)
        assert native==polars_charts.prepare(native_id,config)
        assert native['data'][0]['open']==native['data'][0]['close']
        assert native['data'][0]['direction']=='up'
        native_response=client.post(f'/api/datasets/{native_id}/chart',json=config.model_dump())
        assert native_response.status_code==200,native_response.text
        assert native_response.json()['data'][0]['direction']=='up'


def test_direction_preserves_native_prices_when_rendered_floats_merge():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES (DATE '2025-01-01',9007199254740992::HUGEINT,9007199254740993::HUGEINT,9007199254740991::HUGEINT,9007199254740994::HUGEINT)) q(t,o,c,l,h)"
        result,source=compute(con,sql)
        row=result['data'][0]
        assert row['open']==row['close']
        assert row['direction']=='up'
        assert result['ohlc']['direction_basis']=='native_prices'
        assert result['ohlc']['projection_warning']
        replay(result,source)
        decimal,_=compute(con,"SELECT * FROM (VALUES (DATE '2025-01-01',1.000000000000000002::DECIMAL(38,18),1.000000000000000001::DECIMAL(38,18),0::DECIMAL(38,18),2::DECIMAL(38,18))) q(t,o,c,l,h)")
        assert decimal['data'][0]['open']==decimal['data'][0]['close']
        assert decimal['data'][0]['direction']=='down'
