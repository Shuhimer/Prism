"""Native interval identity, milestones and bounded full Gantt contracts."""
from datetime import datetime,timezone
import json

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.gantt import run


def compute(con,sql,*,end='finish',resource='resource',zone='UTC'):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config=ChartConfig.model_construct(kind='gantt',x='start',y=end,group='task',time_zone=zone).model_copy(update={'resource':resource})
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'gantt','source_rows':n,'total_rows':n,'engine':'duckdb','note':''}),source


def replay(result,source):
    for row,choice in zip(result['data'],result['selections']):
        assert all(item['operator']=='in' for item in choice['conditions'])
        assert {item['column'] for item in choice['conditions']}=={source.config.x,source.config.y,source.config.group,*([source.config.resource] if source.config.resource else [])}
        where=engine.where([CrossFilter(**item) for item in choice['conditions']],source.columns)
        count=source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]
        assert count==row['matching_tuple_rows']
    json.dumps(result,allow_nan=False)


def test_native_ns_positive_collapse_milestones_and_exact_duplicate_selection():
    with duckdb.connect() as con:
        con.execute("SET TimeZone='UTC'")
        sql="SELECT * FROM (VALUES('task',TIMESTAMP_NS '2025-01-01 00:00:00.000000001',TIMESTAMP_NS '2025-01-01 00:00:00.000000002','r'),('task',TIMESTAMP_NS '2025-01-01 00:00:00.000000002',TIMESTAMP_NS '2025-01-01 00:00:00.000000003','r'),('task',TIMESTAMP_NS '2025-01-01 00:00:00.000000001',TIMESTAMP_NS '2025-01-01 00:00:00.000000002','r'),('mile',TIMESTAMP_NS '2025-01-01',TIMESTAMP_NS '2025-01-01','r')) q(task,start,finish,resource)"
        result,source=compute(con,sql)
        assert len(result['data'])==4 and len({row['lane'] for row in result['data']})==4
        positive=[row for row in result['data'] if row['task_value']=='task']
        assert all(not row['milestone'] and row['coordinate_collapsed'] for row in positive)
        assert all(row['duration_ns_text']=='1' for row in positive)
        assert sorted(row['matching_tuple_rows'] for row in positive)==[1,2,2]
        assert result['gantt']['milestone_count']==1 and result['gantt']['collapsed_count']==3
        assert result['gantt']['overlap_brush'] is False
        replay(result,source)


def test_same_column_milestones_null_literal_task_resource_and_date_utc():
    with duckdb.connect() as con:
        sql="SELECT * FROM (VALUES(NULL::VARCHAR,DATE '2025-01-01',NULL::VARCHAR),('(결측)',DATE '2025-01-02','(결측)'),('',DATE '2025-01-03','')) q(task,start,resource)"
        result,source=compute(con,sql,end='start',zone='America/New_York')
        assert result['gantt']['time_zone']=='UTC'
        assert all(row['milestone'] and row['duration_ns_text']=='0' for row in result['data'])
        assert {row['label'] for row in result['data']}=={'(결측)','"(결측)"','""'}
        assert {row['resource'] for row in result['data']}=={'(결측)','"(결측)"','""'}
        replay(result,source)


@pytest.mark.parametrize('expression',[
    "NULL::TIMESTAMP, TIMESTAMP '2025-01-02'",
    "TIMESTAMP '2025-01-02', NULL::TIMESTAMP",
    "TIMESTAMP '2025-01-02', TIMESTAMP '2025-01-01'",
    "TIMESTAMP 'infinity', TIMESTAMP 'infinity'",
])
def test_missing_nonfinite_and_reverse_errors(expression):
    with duckdb.connect() as con:
        with pytest.raises(HTTPException,match='endpoint|end|finite|Missing|start'):
            compute(con,f'''SELECT 'task' AS task,a AS "start",b AS finish FROM (VALUES({expression})) q(a,b)''',resource='')


def test_mixed_ns_us_reverse_is_not_masked_by_implicit_sql_cast():
    with duckdb.connect() as con:
        sql='''SELECT 'task' AS task,TIMESTAMP_NS '2025-01-01 00:00:00.000000001' AS "start",TIMESTAMP '2025-01-01' AS finish'''
        with pytest.raises(HTTPException,match='end|start'):
            compute(con,sql,resource='')


@pytest.mark.parametrize('n',[2000,2001])
def test_full_interval_cap_no_latest_subset(n):
    with duckdb.connect() as con:
        sql=f'''SELECT 'task' AS task,TIMESTAMP '2025-01-01'+i*INTERVAL '1 minute' AS "start",TIMESTAMP '2025-01-01'+(i+2)*INTERVAL '1 minute' AS finish FROM range({n}) q(i)'''
        if n==2001:
            with pytest.raises(HTTPException,match='2000|2,000'):
                compute(con,sql,resource='')
        else:
            result,_=compute(con,sql,resource='')
            assert result['gantt']['source_rows']==n==result['gantt']['displayed_rows']
            assert len(result['data'])==n and result['gantt']['lane_count']==n
            assert result['gantt']['display_policy']=='all_bounded_intervals'


def test_actual_http_tz_entrypoints_and_native_membership_grants(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    from app.cluster.shared_boards import selectable_columns
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'gantt.sqlite3')
    start=datetime(2025,3,8,17,tzinfo=timezone.utc)
    finish=datetime(2025,3,9,16,tzinfo=timezone.utc)
    stream=io.BytesIO()
    pl.DataFrame({'start':[start,start],'finish':[finish,finish],'task':['a','a'],'resource':['r','r']}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('gantt.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='gantt',x='start',y='finish',group='task',resource='resource',time_zone='America/New_York')
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        assert result['data'][0]['duration_ns_text']==str(23*3600*1000000000)
        assert result['gantt']['time_zone']=='America/New_York'
        assert selectable_columns([{'id':'tasks','datasetId':identifier,'config':config.model_dump()}],identifier,
                                  {'start':'TIMESTAMP WITH TIME ZONE','finish':'TIMESTAMP WITH TIME ZONE','task':'VARCHAR','resource':'VARCHAR'})=={'start':{'in'},'finish':{'in'},'task':{'in'},'resource':{'in'}}
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':result['selections'][0]['conditions']})
        assert filtered.status_code==200,filtered.text
        assert filtered.json()['source_rows']==2
        bar=ChartConfig(kind='bar',x='task',y='task',aggregation='count',cross_filters=result['selections'][0]['conditions'])
        sql_bar=sql_charts.prepare(identifier,bar)
        polars_bar=polars_charts.prepare(identifier,bar)
        assert sql_bar['source_rows']==polars_bar['source_rows']==2
        assert sql_bar['data']==polars_bar['data']


@pytest.mark.parametrize('start,end,hours',[
    ("DATE '2025-01-01'","TIMESTAMP '2025-01-02 01:00:00'",25),
    ("TIMESTAMP '2025-01-01 23:00:00'","DATE '2025-01-02'",1),
])
def test_either_date_endpoint_forces_effective_utc(start,end,hours):
    with duckdb.connect() as con:
        sql=f'''SELECT 'task' AS task,{start} AS "start",{end} AS finish'''
        result,source=compute(con,sql,resource='',zone='America/New_York')
        assert result['time_zone']=='UTC' and result['gantt']['time_zone']=='UTC'
        assert result['gantt']['requested_time_zone']=='America/New_York'
        assert result['data'][0]['duration_ns_text']==str(hours*3600*1000000000)
        replay(result,source)
