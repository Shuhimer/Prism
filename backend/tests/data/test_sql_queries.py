"""Query boundaries, real uploaded databases and execution-time date recipes."""
from datetime import datetime,timezone,date
import pytest
from fastapi import HTTPException
from app.features.connections.query.spec import QuerySpec,resolve
from app.features.connections.query.validation import validate
from app.features.connections.query.execution import run,render
from ..support.database_files import client,database

@pytest.mark.parametrize('kind',['sqlite','duckdb'])
def test_query_preview_and_materialization(client,tmp_path,kind):
    path=database(tmp_path,kind)
    response=client.post('/api/admin/connections/files',data={'alias':'query_db','kind':kind},files={'file':(path.name,path.read_bytes())})
    assert response.status_code==200,response.text
    spec={'connection':'query_db','name':'Filtered','sql':'SELECT id, amount * :factor AS total FROM main.sales WHERE id >= :id ORDER BY id','parameters':{'factor':{'type':'number','value':'2'},'id':{'type':'integer','value':'2'}}}
    result=run(spec,True)
    assert result['rows']==[{'id':2,'total':61.0}]
    assert result['parameters']=={'factor':2.0,'id':2}
    assert run(spec)['rows']==1
    # A hostile value remains a value, never SQL syntax.
    spec['sql']='SELECT id FROM main.sales WHERE CAST(id AS TEXT) = :value'
    spec['parameters']={'value':{'value':"1' OR 1=1 --"}}
    assert run(spec,True)['rows']==[]
    response=client.post('/api/connectors/query/test',json=spec)
    assert response.status_code==202,response.text
    import time
    from app import jobs
    deadline=__import__('time').monotonic()+10
    while (job:=jobs.get(response.json()['id']))['status'] in {'queued','running'} and time.monotonic()<deadline: time.sleep(.02)
    assert job['status']=='succeeded' and job['result']['value']['rows']==[]

@pytest.mark.parametrize('kind',['sqlite','duckdb'])
def test_agent_sql_uses_uploaded_database_and_reuses_persisted_preview(client,tmp_path,monkeypatch,kind):
    import time
    from app import agent_runs,jobs
    from app.features.agent_support.app_tools import execute,OperationRequest
    path=database(tmp_path,kind)
    assert client.post('/api/admin/connections/files',data={'alias':'agent_query_db','kind':kind},files={'file':(path.name,path.read_bytes())}).status_code==200
    monkeypatch.setattr(agent_runs,'tool_key',lambda name,payload:'actual-agent-preview-'+kind)
    request=OperationRequest(operation='sql.test',arguments={'connection':'agent_query_db','sql':'SELECT id FROM main.sales WHERE id=:row_id','parameters':{'row_id':{'type':'integer','value':'2'}}})
    first=execute(request,apply_changes=True)['result']
    assert execute(request,apply_changes=True)['result']['id']==first['id']
    deadline=time.monotonic()+10
    while (job:=jobs.get(first['id']))['status'] in {'queued','running'} and time.monotonic()<deadline:time.sleep(.02)
    assert job['status']=='succeeded',job.get('error')
    assert job['result']['value']['rows']==[{'id':2}]

@pytest.mark.parametrize('sql',[
 'DELETE FROM main.sales','SELECT * FROM main.sales; DROP TABLE main.sales',
 'WITH x AS (DELETE FROM main.sales RETURNING *) SELECT * FROM x',
 'SELECT * FROM main.secret','WITH x AS (SELECT * FROM main.secret) SELECT * FROM x',
 "SELECT * FROM read_csv('/etc/passwd')", "SELECT load_extension('evil') FROM main.sales",
 'SELECT * INTO copied FROM main.sales','SELECT * FROM main.sales FOR UPDATE',
 'SELECT * FROM other.main.sales','SELECT pg_sleep(100) FROM main.sales',
 'SELECT * FROM main.sales UNION SELECT * FROM main.secret',
])
def test_reject_unsafe_or_unapproved_sql(sql):
    with pytest.raises(HTTPException):validate(QuerySpec(connection='db',sql=sql),{'kind':'postgres','tables':['main.sales']})

@pytest.mark.parametrize('kind',['postgres','mysql','oracle','sqlserver','sqlite','duckdb','clickhouse','trino','snowflake','jdbc'])
def test_cte_join_aggregate_and_bind_rendering(kind):
    spec=QuerySpec(connection='db',sql='WITH x AS (SELECT id, amount FROM main.sales WHERE amount > :minimum) SELECT x.id, SUM(x.amount) AS total FROM x JOIN main.customers c ON x.id=c.id GROUP BY x.id',parameters={'minimum':{'type':'number','value':'0'}})
    tree,dialect=validate(spec,{'kind':kind,'tables':['main.sales','main.customers']})
    query,names=render(tree,dialect,kind=='jdbc')
    assert names==['minimum']
    assert ('?' if kind=='jdbc' else ':minimum') in query

def test_timezone_offsets_and_fresh_execution_dates():
    spec=QuerySpec(connection='db',sql='SELECT * FROM main.sales WHERE dt=:dt',timezone='Asia/Seoul',parameters={'dt':{'source':'today','offset_days':-1,'format':'compact_date'},'now':{'source':'now','format':'native'}})
    before=datetime(2026,11,4,14,59,tzinfo=timezone.utc);after=datetime(2026,11,4,15,1,tzinfo=timezone.utc)
    assert resolve(spec,before)[0]['dt']=='20261103'
    assert resolve(spec,after)[0]['dt']=='20261104'
    assert resolve(spec,after)[0]['now']==datetime(2026,11,5,0,1)
    spec.parameters['dt'].format='native'
    assert resolve(spec,after)[0]['dt']==date(2026,11,4)

def test_missing_params_and_invalid_values_rejected():
    with pytest.raises(HTTPException):validate(QuerySpec(connection='db',sql='SELECT * FROM main.sales WHERE id=:id'),{'kind':'sqlite','tables':['main.sales']})
    with pytest.raises(HTTPException):resolve(QuerySpec(connection='db',sql='x',parameters={'x':{'type':'number','value':'nan'}}))

def test_late_non_null_batches_preserve_types(client,tmp_path):
    import sqlite3
    path=tmp_path/'wide.sqlite'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE sales(id INTEGER,value DOUBLE)');conn.executemany('INSERT INTO sales VALUES(?,?)',[(i,None if i<9000 else 1.5) for i in range(10000)])
    assert client.post('/api/admin/connections/files',data={'alias':'late','kind':'sqlite'},files={'file':(path.name,path.read_bytes())}).status_code==200
    result=run({'connection':'late','sql':'SELECT * FROM main.sales ORDER BY id','name':'late values'})
    assert result['rows']==10000
    assert any(c['name']=='value' and c['dtype'].lower() in {'double','float64'} for c in result['columns'])


def test_refresh_resolves_recipes_on_every_execution(source,monkeypatch):
    from ..support.managed_sources import refresh
    from app import managed_sources as m
    from app.features.connections.query import execution
    from app import polars_engine
    import sqlite3
    with sqlite3.connect(source) as conn:
        conn.execute('ALTER TABLE facts ADD COLUMN dt TEXT')
        conn.execute("UPDATE facts SET dt=CASE id WHEN 1 THEN '20261104' ELSE '20261105' END")
    clock=[datetime(2026,11,4,0,tzinfo=timezone.utc)]
    monkeypatch.setattr(execution,'resolve',lambda spec:resolve(spec,clock[0]))
    state=m.create(m.Create(connection='source',name='rolling query',sql='SELECT * FROM main.facts WHERE dt=:dt',parameters={'dt':{'source':'today','format':'compact_date'}},timezone='UTC',refresh_interval_seconds=60))
    assert refresh(state['id'])['status']=='succeeded'
    first=m.detail(state['id'])['current_version_id']
    assert polars_engine.source(first).collect()['id'].to_list()==[1]
    clock[0]=datetime(2026,11,5,0,tzinfo=timezone.utc)
    assert refresh(state['id'])['status']=='succeeded'
    second=m.detail(state['id'])['current_version_id']
    assert second!=first and polars_engine.source(second).collect()['id'].to_list()==[2]
    assert m.detail(state['id'])['parameters']['dt']['source']=='today'

from ..support.managed_sources import source


def test_invalid_managed_query_configuration_is_validation_error(client):
    for body in [{'connection':'db','name':'n'}, {'connection':'db','name':'n','sql':'SELECT * FROM main.sales','timezone':'invalid/zone'}]:
        assert client.post('/api/managed-sources',json=body).status_code==422


def test_snapshot_limits_and_cluster_query_dispatch(client,tmp_path,monkeypatch):
    path=database(tmp_path,'sqlite')
    assert client.post('/api/admin/connections/files',data={'alias':'limits','kind':'sqlite'},files={'file':(path.name,path.read_bytes())}).status_code==200
    spec={'connection':'limits','sql':'SELECT * FROM main.sales','name':'limited'}
    from app.cluster.operations import execute
    assert len(execute('connector_query_preview',{'spec':spec})['value']['rows'])==2
    monkeypatch.setenv('PRISM_CONNECTOR_MAX_ROWS','1')
    with pytest.raises(HTTPException) as exc:run(spec)
    assert exc.value.status_code==413
    from app import storage
    assert list((storage.catalog_path().parent/'connector-staging').iterdir())==[]

@pytest.mark.parametrize('kind',['sqlite','duckdb'])
def test_query_declared_nullable_types_survive_empty_values(client,tmp_path,kind):
    from app import polars_engine
    if kind=='sqlite':
        import sqlite3
        path=tmp_path/'declared.sqlite';conn=sqlite3.connect(path)
    else:
        import duckdb
        path=tmp_path/'declared.duckdb';conn=duckdb.connect(str(path))
    try:
        conn.execute('CREATE TABLE sales(id INTEGER, amount DOUBLE, code VARCHAR)')
        conn.execute("INSERT INTO sales VALUES(1,NULL,NULL),(2,12.5,'123')")
        if kind=='sqlite':conn.commit()
    finally:conn.close()
    response=client.post('/api/admin/connections/files',data={'alias':'declared','kind':kind},files={'file':(path.name,path.read_bytes())})
    assert response.status_code==200,response.text
    schemas=[]
    for selected in (1,2):
        output=run({'connection':'declared','sql':'SELECT s.amount AS value, s.code FROM main.sales s WHERE id=:id','parameters':{'id':{'type':'integer','value':str(selected)}}})
        schemas.append(polars_engine.source(output['id']).collect_schema())
    assert schemas[0]==schemas[1]
    assert str(schemas[0]['code'])=='String'
    assert str(schemas[0]['value'])=='Float64'


def test_duckdb_query_preserves_declared_decimal_precision(client,tmp_path):
    import duckdb
    from app import polars_engine
    path=tmp_path/'decimals.duckdb'
    with duckdb.connect(str(path)) as conn:
        conn.execute('CREATE TABLE sales(id INTEGER, amount DECIMAL(18,2))')
        conn.execute('INSERT INTO sales VALUES(1,1.00),(2,100.00),(3,NULL)')
    response=client.post('/api/admin/connections/files',data={'alias':'decimals','kind':'duckdb'},files={'file':(path.name,path.read_bytes())})
    assert response.status_code==200,response.text
    for selected in (1,2,3):
        output=run({'connection':'decimals','sql':'SELECT amount FROM main.sales WHERE id=:id','parameters':{'id':{'type':'integer','value':str(selected)}}})
        assert str(polars_engine.source(output['id']).collect_schema()['amount'])=='Decimal(precision=18, scale=2)'


def test_shared_execution_deadline_interrupts_real_sqlite_query():
    from contextlib import ExitStack
    from sqlalchemy import create_engine
    from sqlalchemy.exc import OperationalError
    from app.features.connections.drivers import execution_deadline
    engine=create_engine('sqlite://')
    try:
        with engine.connect() as conn, ExitStack() as resources:
            execution_deadline(conn,'sqlite',.01,resources)
            with pytest.raises(OperationalError,match='interrupted'):
                conn.exec_driver_sql('WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<100000000) SELECT sum(x) FROM n')
    finally:
        engine.dispose()


def test_sqlite_temporal_and_decimal_raw_values_remain_readable():
    from sqlalchemy import create_engine,text
    from sqlglot import parse_one
    from app.features.connections.query.schema import result_types,array
    with create_engine('sqlite://').connect() as conn:
        conn.execute(text('CREATE TABLE sales(amount NUMERIC(18,2), day DATE, stamp TIMESTAMP)'))
        conn.execute(text("INSERT INTO sales VALUES(12.50,'2026-11-05','2026-11-05 12:00:00')"))
        query='SELECT * FROM sales'
        result=conn.execute(text(query))
        declared=result_types(conn,result,'sqlite',parse_one(query))
        row=result.fetchone()
        assert [array([value],declared[name]).to_pylist()[0] for name,value in zip(result.keys(),row)]==[12.5,'2026-11-05','2026-11-05 12:00:00']


def test_oracle_driver_metadata_for_null_first_batches():
    from types import SimpleNamespace
    import oracledb
    import pyarrow as pa
    from app.features.connections.query.schema import result_types, array

    description = [
        ('AMOUNT', oracledb.DB_TYPE_BINARY_DOUBLE, None, None, None, None, True),
        ('EVENT_AT', oracledb.DB_TYPE_TIMESTAMP, None, None, None, None, True),
        ('CODE', oracledb.DB_TYPE_NUMBER, None, None, 12, 0, True),
    ]
    result = SimpleNamespace(keys=lambda: ['amount', 'event_at', 'code'],
                             cursor=SimpleNamespace(description=description))
    types = result_types(None, result, 'oracle', None)
    assert types == {'amount': pa.float64(), 'event_at': pa.timestamp('us'),
                     'code': pa.decimal128(12, 0)}
    assert array([None], types['amount']).type == pa.float64()
    assert array([1], types['code']).to_pylist() == [1]


def test_oracle_text_and_zoned_columns_keep_types_when_every_value_is_null(tmp_path):
    from datetime import datetime
    from types import SimpleNamespace
    import oracledb
    import pyarrow as pa
    import pyarrow.parquet as pq
    from app.features.connections.query.execution import write_parquet
    from app.features.connections.query.schema import result_types

    text = ['NVARCHAR', 'NCHAR', 'CLOB', 'NCLOB', 'LONG', 'LONG_NVARCHAR']
    names = [*text, 'TIMESTAMP_TZ', 'TIMESTAMP_LTZ']
    description = [(name, getattr(oracledb, 'DB_TYPE_' + name), None, None, None, None, True)
                   for name in names]
    declared = result_types(None, SimpleNamespace(
        keys=lambda: names, cursor=SimpleNamespace(description=description)), 'oracle', None)
    # The driver discards zone information, so the column must not claim UTC.
    expected = [pa.string()] * len(text) + [pa.timestamp('us')] * 2
    filled = ('가',) * len(text) + (datetime(2026, 1, 2, 12, 30),) * 2
    for label, row in [('null', (None,) * len(names)), ('filled', filled)]:
        batches = iter([[row]])
        path = tmp_path / f'{label}.parquet'
        assert write_parquet(names, lambda n: next(batches, None), declared, path) == 1
        table = pq.read_table(path)
        assert table.schema.types == expected
        assert tuple(table.to_pylist()[0].values()) == row
