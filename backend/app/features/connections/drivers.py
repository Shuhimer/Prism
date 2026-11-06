"""Shared driver-specific connection options for probes and extraction."""

def connection_args(kind,timeout):
    return {'mysql':{'connect_timeout':timeout,'read_timeout':timeout,'write_timeout':timeout},'mariadb':{'connect_timeout':timeout,'read_timeout':timeout,'write_timeout':timeout},'oracle':{'tcp_connect_timeout':timeout},'sqlserver':{'timeout':timeout},'trino':{'request_timeout':timeout},'snowflake':{'login_timeout':timeout,'network_timeout':timeout},'duckdb':{'read_only':True,'config':{'enable_external_access':'false','autoinstall_known_extensions':'false','autoload_known_extensions':'false'}},'sqlite':{'timeout':timeout}}.get(kind,{})


def execution_deadline(conn, kind, timeout, resources):
    """Apply execution limits to both table and query extraction, not only connect."""
    import time
    import threading
    if kind in {'postgres','postgresql'}:
        conn.exec_driver_sql('SET TRANSACTION READ ONLY')
        conn.exec_driver_sql(f'SET LOCAL statement_timeout = {int(timeout)*1000}')
    elif kind in {'mysql','mariadb'}:
        conn.exec_driver_sql('SET TRANSACTION READ ONLY')
        if kind=='mysql':conn.exec_driver_sql(f'SET SESSION MAX_EXECUTION_TIME={int(timeout)*1000}')
        else:conn.exec_driver_sql(f'SET SESSION max_statement_time={int(timeout)}')
    elif kind=='oracle':
        conn.exec_driver_sql('SET TRANSACTION READ ONLY')
        conn.connection.driver_connection.call_timeout=int(timeout)*1000
    elif kind=='sqlite':
        deadline=time.monotonic()+timeout
        raw=conn.connection.driver_connection
        raw.execute('PRAGMA query_only=ON')
        raw.set_progress_handler(lambda:int(time.monotonic()>deadline),10000)
        resources.callback(raw.set_progress_handler,None,0)
    elif kind=='duckdb':
        timer=threading.Timer(timeout,conn.connection.driver_connection.interrupt)
        timer.daemon=True;timer.start();resources.callback(timer.cancel)
