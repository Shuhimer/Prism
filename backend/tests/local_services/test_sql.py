"""Actual database engines through connection registration and dataset query APIs."""
from contextlib import contextmanager
from datetime import date,datetime
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.pool import NullPool
from ..support.local_services import container,password,eventually,job

@contextmanager
def database(kind,root):
    secret=password()
    if kind in {'mysql','mariadb'}:
        image='mysql:8.4' if kind=='mysql' else 'mariadb:11.4'
        prefix='MYSQL' if kind=='mysql' else 'MARIADB'
        with container(root,image,3306,environment={prefix+'_ROOT_PASSWORD':secret,prefix+'_DATABASE':'analytics',prefix+'_USER':'qa_reader',prefix+'_PASSWORD':secret}) as (service,port):
            url=f'mysql+pymysql://qa_reader:{secret}@127.0.0.1:{port}/analytics'
            engine=create_engine(url,poolclass=NullPool,connect_args={'connect_timeout':2})
            def ready():
                with engine.connect() as connection:connection.execute(text('SELECT 1'))
            eventually(ready,service=service)
            yield engine,url,'analytics.orders','DOUBLE','DATETIME','BOOLEAN'
            engine.dispose()
    elif kind=='sqlserver':
        with container(root,'mcr.microsoft.com/mssql/server:2022-latest',1433,environment={'ACCEPT_EULA':'Y','MSSQL_PID':'Developer','MSSQL_SA_PASSWORD':secret,'MSSQL_MEMORY_LIMIT_MB':'1536'},memory='2g') as (service,port):
            url=f'mssql+pyodbc://sa:{secret.replace("!","%21")}@127.0.0.1:{port}/master?driver=FreeTDS&TDS_Version=7.4'
            engine=create_engine(url,poolclass=NullPool,connect_args={'timeout':2})
            def ready():
                with engine.connect() as connection:connection.execute(text('SELECT 1'))
            eventually(ready,240,service=service)
            yield engine,url,'dbo.orders','FLOAT','DATETIME2','BIT'
            engine.dispose()
    elif kind=='oracle':
        with container(root,'gvenzl/oracle-free:23-slim-faststart',1521,environment={'ORACLE_PASSWORD':secret,'APP_USER':'qa_reader','APP_USER_PASSWORD':secret},memory='3g',options=('--shm-size','1g')) as (service,port):
            url=f'oracle+oracledb://qa_reader:{secret}@127.0.0.1:{port}/?service_name=FREEPDB1'
            engine=create_engine(url,poolclass=NullPool,connect_args={'tcp_connect_timeout':2})
            def ready():
                with engine.connect() as connection:connection.execute(text('SELECT 1 FROM DUAL'))
            eventually(ready,300,service=service)
            yield engine,url,'QA_READER.ORDERS','BINARY_DOUBLE','TIMESTAMP','NUMBER(1)'
            engine.dispose()
    elif kind=='clickhouse':
        from pathlib import Path
        tuning=Path(root)/'local-memory.xml'
        tuning.write_text('<clickhouse><background_schedule_pool_size>16</background_schedule_pool_size><background_buffer_flush_schedule_pool_size>4</background_buffer_flush_schedule_pool_size><max_thread_pool_size>1024</max_thread_pool_size></clickhouse>')
        tuning.chmod(0o644)
        with container(root,'clickhouse/clickhouse-server:25.3-alpine',8123,environment={'CLICKHOUSE_USER':'qa_reader','CLICKHOUSE_PASSWORD':secret,'CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT':'1'},memory='2g',options=('--mount',f'type=bind,src={tuning},dst=/etc/clickhouse-server/config.d/local-memory.xml,readonly')) as (service,port):
            url=f'clickhousedb://qa_reader:{secret}@127.0.0.1:{port}/default'
            engine=create_engine(url,poolclass=NullPool,connect_args={'connect_timeout':2,'send_receive_timeout':3})
            def ready():
                with engine.connect() as connection:connection.execute(text('SELECT 1'))
            eventually(ready,service=service)
            yield engine,url,'default.orders','Float64','DateTime64(3)','Bool'
            engine.dispose()
    elif kind=='trino':
        from pathlib import Path
        jvm=Path(root)/'jvm.config';jvm.write_text('-server\n-Xmx512M\n-XX:+UseG1GC\n-XX:+ExitOnOutOfMemoryError\n')
        catalog=Path(root)/'memory.properties';catalog.write_text('connector.name=memory\n')
        jvm.chmod(0o644);catalog.chmod(0o644)
        options=('--mount',f'type=bind,src={jvm},dst=/etc/trino/jvm.config,readonly','--mount',f'type=bind,src={catalog},dst=/etc/trino/catalog/memory.properties,readonly')
        with container(root,'trinodb/trino:475',8080,options=options,memory='1g') as (service,port):
            url=f'trino://qa_reader@127.0.0.1:{port}/memory/analytics'
            engine=create_engine(url,poolclass=NullPool)
            def ready():
                with engine.connect() as connection:connection.execute(text('SELECT 1'))
            eventually(ready,service=service)
            with engine.begin() as connection:connection.execute(text('CREATE SCHEMA memory.analytics'))
            yield engine,url,'analytics.orders','DOUBLE','TIMESTAMP','BOOLEAN'
            engine.dispose()
    else:raise ValueError(kind)

def wait_for_oracle_snapshot(engine):
    import time
    from sqlalchemy.exc import DatabaseError

    deadline = time.monotonic() + 15
    while True:
        try:
            with engine.connect() as conn:
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                count = conn.exec_driver_sql("SELECT COUNT(*) FROM QA_READER.ORDERS").scalar_one()
                assert count == 200
                return
        except DatabaseError as exc:
            error = exc.orig.args[0] if exc.orig.args else None
            if getattr(error, "code", None) != 1466 or time.monotonic() >= deadline:
                raise
            time.sleep(0.5)


@pytest.mark.parametrize('kind',['mysql','mariadb','sqlserver','oracle','clickhouse','trino'])
def test_sql_database_roundtrip(client,tmp_path,kind,monkeypatch):
    if kind == 'oracle':
        # The public job deliberately redacts SQL errors. Record only diagnostic
        # codes and frame names for this disposable test, never SQL or credentials.
        from app.features.connections.query import execution
        from fastapi import HTTPException
        from traceback import extract_tb
        run_query = execution.run

        def diagnosed_query(*args, **kwargs):
            try:
                return run_query(*args, **kwargs)
            except HTTPException as exc:
                cause = exc.__cause__
                if cause is not None:
                    driver = getattr(cause, 'orig', cause)
                    code = getattr(driver.args[0], 'full_code', None) if driver.args else None
                    frames = [(f.name, f.lineno) for f in extract_tb(cause.__traceback__)]
                    print('Oracle query failure', type(cause).__name__, code, frames)
                raise

        monkeypatch.setattr(execution, 'run', diagnosed_query)
    if kind == 'trino':
        pytest.importorskip('trino', reason='Install requirements-trino.lock for this optional service')
    with database(kind,tmp_path) as (engine,uri,table,float_type,time_type,bool_type):
        integer='NUMBER(19)' if kind=='oracle' else 'BIGINT'
        varchar='VARCHAR2(80)' if kind=='oracle' else 'VARCHAR(80)'
        values=[{'id':i,'group_name':['A','B','C'][i%3],'amount':i*1.25,'event_date':date(2026,1,i%28+1),'event_at':datetime(2026,1,i%28+1,12,30),'active':i%2,'note':None if i%7==0 else 'value '+str(i),'optional_number':None if i<190 else i*.5} for i in range(1,201)]
        if kind=='clickhouse':
            from urllib.parse import urlsplit
            from clickhouse_connect import get_client
            address=urlsplit(uri)
            native=get_client(host=address.hostname,port=address.port,username=address.username,password=address.password)
            native.command('CREATE TABLE default.orders (id Int64, group_name String, amount Float64, event_date Date, event_at DateTime64(3), active Bool, note Nullable(String), optional_number Nullable(Float64)) ENGINE=Memory')
            native.insert('default.orders',[list(row.values()) for row in values],column_names=list(values[0]))
            native.close()
        else:
            with engine.begin() as connection:
                connection.execute(text(f'CREATE TABLE {table} (id {integer}, group_name {varchar}, amount {float_type}, event_date DATE, event_at {time_type}, active {bool_type}, note {varchar}, optional_number {float_type})'))
                if kind=='trino':
                    rows=[]
                    for row in values:
                        note='NULL' if row['note'] is None else "'"+row['note']+"'"
                        number='NULL' if row['optional_number'] is None else str(row['optional_number'])
                        rows.append(f"({row['id']}, '{row['group_name']}', {row['amount']}, DATE '{row['event_date']}', TIMESTAMP '{row['event_at']}', {'true' if row['active'] else 'false'}, {note}, {number})")
                    connection.execute(text(f'INSERT INTO {table} VALUES '+','.join(rows)))
                else:connection.execute(text(f'INSERT INTO {table} VALUES (:id,:group_name,:amount,:event_date,:event_at,:active,:note,:optional_number)'),values)
        if kind == 'oracle':
            # A read-only snapshot immediately after DDL can return ORA-01466.
            # Establish fixture readiness separately, without retrying the API call.
            wait_for_oracle_snapshot(engine)
        spec={'alias':'qa_'+kind,'kind':kind,'settings':{'tables':[table]},'secrets':{'dsn':uri}}
        registered=client.post('/api/admin/connections',json=spec)
        assert registered.status_code==200,registered.text
        public=registered.json();assert uri not in client.get('/api/admin/connections').text
        job(client,client.post('/api/admin/connections/'+spec['alias']+'/test',json={'revision':public['revision']}))
        query={'connection':spec['alias'],'name':kind+' real query','sql':f'SELECT * FROM {table} WHERE id >= :minimum ORDER BY id','parameters':{'minimum':{'type':'integer','value':'1'}},'timeout_seconds':20}
        preview=job(client,client.post('/api/connectors/query/test',json=query))
        assert len(preview['rows'])==100 and preview['truncated']
        if kind == 'oracle':
            first = {name.lower(): value for name, value in preview['rows'][0].items()}
            assert float(first['amount']) == 1.25
            assert first['optional_number'] is None
            assert str(first['event_date']).startswith('2026-01-02')
            assert '12:30' in str(first['event_at'])
            assert first['note'] == 'value 1'
            assert next(value for name, value in preview['rows'][6].items() if name.lower() == 'note') is None
        imported=job(client,client.post('/api/connectors/query',json=query))
        assert imported['rows']==200
        columns={column['name'].lower():column['dtype'].upper() for column in imported['columns']}
        assert any(value in columns['amount'] for value in ['DOUBLE','FLOAT','DECIMAL','REAL'])
        assert any(value in columns['optional_number'] for value in ['DOUBLE','FLOAT','DECIMAL','REAL'])
        result=job(client,client.post('/api/datasets/'+imported['id']+'/analysis?background=true',json={'method':'descriptive','features':[next(column['name'] for column in imported['columns'] if column['name'].lower()=='amount')],'persist_model':False}))
        assert result
        query['parameters']['minimum']['value']='195'
        filtered=job(client,client.post('/api/connectors/query',json=query))
        assert filtered['rows']==6
        denied=client.post('/api/connectors/query/test',json={**query,'sql':'DELETE FROM '+table,'parameters':{}})
        assert denied.status_code==422
