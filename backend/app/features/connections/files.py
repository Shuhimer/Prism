"""Uploaded embedded databases: immutable service-owned files, never client paths."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
from uuid import uuid4
from fastapi import HTTPException
from ... import accounts, storage
from ...cluster.context import enabled

KINDS={'sqlite','duckdb'}
EXTENSIONS={'sqlite':{'.db','.sqlite','.sqlite3'},'duckdb':{'.db','.duckdb'}}
DUCK_CONFIG={'enable_external_access':'false','autoinstall_known_extensions':'false','autoload_known_extensions':'false'}

def folder():
    root=storage.catalog_path().parent/'connection-files'
    root.mkdir(parents=True,exist_ok=True)
    return root


def inspect_file(path,kind):
    try:
        if kind=='sqlite':
            with path.open('rb') as stream:
                if stream.read(16)!=b'SQLite format 3\x00':raise ValueError('Not SQLite')
            connection=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=10)
            try:
                connection.execute('PRAGMA trusted_schema=OFF')
                tables=['main.'+row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' AND upper(sql) NOT LIKE 'CREATE VIRTUAL%' ORDER BY name LIMIT 501")]
            finally:connection.close()
        else:
            import duckdb
            with duckdb.connect(str(path),read_only=True,config=DUCK_CONFIG) as connection:
                tables=[row[0]+'.'+row[1] for row in connection.execute("SELECT schema_name,table_name FROM duckdb_tables() WHERE NOT internal ORDER BY schema_name,table_name LIMIT 501").fetchall()]
        if not tables or len(tables)>500:raise HTTPException(422,'Upload a database containing between 1 and 500 regular tables. Views and virtual tables are not supported.')
        # Existing relational adapter uses schema.table identifiers.
        if any(len(table.split('.'))!=2 for table in tables):raise HTTPException(422,'Uploaded table names cannot contain dots.')
        return tables
    except HTTPException:raise
    except Exception:raise HTTPException(422,'The database file could not be opened. Upload a complete, compatible SQLite or DuckDB snapshot.') from None


def upload(file,alias,kind,timeout_seconds=60,is_enabled=True,resource_id='',revision=0):
    from .schemas import ConnectionSpec
    from . import repository
    accounts.require_admin()
    if kind not in KINDS:raise HTTPException(422,'Select SQLite or DuckDB.')
    name=Path(file.filename or '').name
    if Path(name).suffix.lower() not in EXTENSIONS[kind]:raise HTTPException(422,'Choose a SQLite (.db, .sqlite, .sqlite3) or DuckDB (.duckdb, .db) file.')
    # Validate names/timeout before receiving another durable object.
    try:spec=ConnectionSpec(alias=alias,kind=kind,timeout_seconds=timeout_seconds,enabled=is_enabled,revision=revision)
    except ValueError:raise HTTPException(422,'Invalid connection name or timeout.') from None
    cleanup_retired()
    staging=folder()/(uuid4().hex+('.sqlite' if kind=='sqlite' else '.duckdb'))
    limit=int(os.environ.get('DATA_VIZ_MAX_UPLOAD_BYTES',str(5*1024**3)))
    descriptor=None;committed=False;size=0
    try:
        with staging.open('xb') as output:
            while chunk:=file.file.read(1024*1024):
                size+=len(chunk)
                if size>limit:raise HTTPException(413,'Database file exceeds the upload size limit.')
                output.write(chunk)
        tables=inspect_file(staging,kind)
        descriptor={'name':name,'size':size,'tables':tables}
        if enabled():
            from ...cluster import blobs
            descriptor['object']=blobs.put(staging,category='connections')
        else:descriptor['local_name']=staging.name
        spec.settings={'file_name':name,'tables':tables,**({'resource_id':resource_id} if resource_id else {})}
        result=repository.save(spec,database_file=descriptor)
        committed=True
        return result
    finally:
        file.file.close()
        if enabled() or not committed:staging.unlink(missing_ok=True)
        # A failed metadata commit leaves an aged, unreferenced S3 object; the
        # existing conservative object collector handles that category.


@contextmanager
def resolve(descriptor):
    if not descriptor:raise HTTPException(422,'Upload the database file in Settings → Data connections.')
    if enabled():
        from ...cluster import blobs
        with blobs.cache_scope():yield blobs.local(descriptor['object'])
    else:
        name=descriptor.get('local_name','')
        if not name or Path(name).name!=name:raise HTTPException(422,'Invalid uploaded database reference.')
        path=folder()/name
        if not path.is_file():raise HTTPException(404,'Uploaded database file is missing.')
        yield path


@contextmanager
def source_url(entry):
    from sqlalchemy.engine import URL
    with resolve(entry.get('_database_file')) as path:
        if entry['kind']=='sqlite':yield URL.create('sqlite',database=path.resolve().as_uri(),query={'mode':'ro','immutable':'1','uri':'true'})
        else:yield URL.create('duckdb',database=str(path))


def remove_local(descriptor):
    if enabled() or not descriptor:return
    name=descriptor.get('local_name','')
    if name and Path(name).name==name:(folder()/name).unlink(missing_ok=True)


def retire_local(descriptor):
    """Give readers holding the old immutable descriptor a full grace period."""
    if enabled() or not descriptor:return
    name=descriptor.get('local_name','')
    if name and Path(name).name==name:
        path=folder()/name
        if path.exists():os.utime(path,None)


def cleanup_retired():
    """Only unreferenced local versions older than 24h; S3 uses its collector."""
    if enabled():return
    import json,time
    from .repository import connection
    with connection() as conn:
        rows=conn.execute('SELECT settings FROM prism_connections').fetchall()
    current={json.loads(row['settings']).get('_database_file',{}).get('local_name') for row in rows}
    for path in folder().iterdir():
        try:
            if path.suffix in {'.sqlite','.duckdb'} and path.name not in current and path.stat().st_mtime<time.time()-86400:
                path.unlink(missing_ok=True)
        except FileNotFoundError:pass  # Another uploader may already have collected it.
