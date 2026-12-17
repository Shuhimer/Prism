"""Shared driver-specific connection options for probes and extraction."""

def driver_available(kind):
    from importlib.util import find_spec
    return kind != "trino" or all(find_spec(package) is not None for package in ("trino", "orjson"))


def connection_args(kind,timeout):
    if not driver_available(kind):
        from fastapi import HTTPException
        raise HTTPException(503, "Install the optional Trino driver on the API and workers.")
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


_DUCKDB_TYPE_ALIASES={'varchar':'character varying','string':'character varying','text':'text','double':'double precision','float8':'double precision','float':'real','float4':'real','decimal':'numeric','tinyint':'smallint','int1':'smallint','int2':'smallint','short':'smallint','int':'integer','int4':'integer','signed':'integer','integer':'integer','int8':'bigint','long':'bigint','hugeint':'numeric','ubigint':'numeric','uinteger':'bigint','usmallint':'integer','utinyint':'smallint','bool':'boolean','logical':'boolean','datetime':'timestamp without time zone','timestamp':'timestamp without time zone','timestamptz':'timestamp with time zone','timetz':'time with time zone','time':'time without time zone'}


def _duckdb_column_type(dialect,declared):
    """Map a DuckDB type name to a SQLAlchemy type without PostgreSQL catalog reflection."""
    import re
    from sqlalchemy import types as t
    match=re.match(r'^\s*([A-Za-z_ ]+?)\s*(?:\((\d+)(?:\s*,\s*(\d+))?\))?\s*$',declared or '')
    if not match: return t.NullType()
    base=match.group(1).lower();args=[int(v) for v in match.groups()[1:] if v is not None]
    base=_DUCKDB_TYPE_ALIASES.get(base,base)
    factory=dialect.ischema_names.get(base)
    if factory is None: return t.NullType()
    if base.endswith('with time zone') and base.startswith(('timestamp','time')):
        try: return factory(timezone=True)
        except TypeError: return t.NullType()
    try: return factory(*args) if args and base in {'numeric','character varying','character'} else factory()
    except TypeError: return t.NullType()


def reflect_columns(conn,kind,table,schema=None):
    """Reflect table columns; DuckDB bypasses SQLAlchemy 2.1 PostgreSQL reflection that needs pg_collation."""
    from sqlalchemy import inspect,text
    if kind!='duckdb': return inspect(conn).get_columns(table,schema=schema)
    # duckdb-engine inherits the PostgreSQL dialect, whose 2.1 column query joins pg_collation (absent in DuckDB).
    schema_name=schema.rsplit('.',1)[-1] if schema else None
    rows=conn.execute(text('SELECT column_name, data_type, is_nullable FROM duckdb_columns() WHERE table_name=:t AND (:s IS NULL OR schema_name=:s) ORDER BY column_index'),{'t':table,'s':schema_name}).all()
    return [{'name':name,'type':_duckdb_column_type(conn.dialect,declared),'nullable':bool(nullable),'default':None} for name,declared,nullable in rows]
