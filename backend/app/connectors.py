"""Administrator-configured read-only external sources; materialize immutable datasets."""
import os
import re
from datetime import timezone
from contextlib import ExitStack
from pathlib import Path, PurePosixPath
from uuid import uuid4
import boto3
import pyarrow as pa
import pyarrow.parquet as pq
import psycopg
from psycopg import sql
from pydantic import BaseModel, Field
from .features.connections.schemas import SFTP_PORT, SFTP_ROOT
from fastapi import APIRouter, HTTPException, Header
from fastapi.responses import JSONResponse
from . import imports, jobs, storage
from .cluster.context import enabled
from .features.connections.repository import credential, aws_credentials

router=APIRouter(prefix='/api/connectors',tags=['connectors'])
FORMATS={'.csv','.json','.jsonl','.ndjson','.parquet','.xlsx','.xls'}

class SqlImport(BaseModel):
    connection: str = Field(min_length=1,max_length=64)
    table: str = Field(min_length=3,max_length=255)
    name: str = Field(min_length=1,max_length=120)
    timeout_seconds: int = Field(default=60,ge=1,le=3600)

class S3Import(BaseModel):
    connection: str = Field(min_length=1,max_length=64)
    key: str = Field(min_length=1,max_length=1024)
    name: str = Field(min_length=1,max_length=120)
    timeout_seconds: int = Field(default=60,ge=1,le=3600)

def authorize_snapshot(spec,kind):
    if kind=='connector_table':
        from .lake_connectors import _entry
        return _entry(spec.model_dump())
    allowed={
        'connector_sql': SQL_KINDS,
        'connector_postgres': {'postgres'},
        'connector_jdbc': {'jdbc'},
        'connector_s3': {'s3'},
        'connector_object': OBJECT_KINDS,
    }
    entry=config().get(spec.connection)
    if not entry or entry.get('kind') not in allowed[kind]:
        messages={'connector_sql':'등록된 SQL 연결을 선택해 주세요.','connector_object':'등록된 객체 연결을 선택해 주세요.'}
        raise HTTPException(422,messages.get(kind,'등록된 연결을 선택해 주세요.'))
    source(spec.connection,entry['kind'])
    if isinstance(spec,SqlImport) and spec.table not in entry.get('tables',[]):
        raise HTTPException(403,'허용된 JDBC 테이블을 선택해 주세요.' if kind=='connector_jdbc' else '허용된 SQL 테이블을 선택해 주세요.')
    return entry


def config():
    from .features.connections.repository import runtime_entries
    return runtime_entries()


def source(alias,kind):
    entry=config().get(alias)
    from .cluster.context import identity
    if entry and enabled() and identity().workspace not in entry.get('workspaces',[]): raise HTTPException(403,'이 워크스페이스에 허용되지 않은 연결입니다.')
    if not entry or entry.get('kind')!=kind: raise HTTPException(422,'등록된 연결을 선택해 주세요.')
    from .features.connections.repository import require_cloud_access
    require_cloud_access(entry)
    return entry

@router.get('')
def catalog():
    value=[]
    for alias,entry in config().items():
        item={'name':alias,'kind':entry['kind'],'revision':entry.get('_revision',0)}
        if enabled():
            from .cluster.context import identity
            if identity().workspace not in entry.get('workspaces',[]): continue
        if entry['kind'] not in {'s3','gcs','azure','https','sftp'}: item['tables']=entry.get('tables',[])
        item['capabilities']={'read_mode':'materialized_snapshot','refresh':'full_extract' if entry['kind'] in SQL_KINDS|{'postgres','jdbc'} else 'new_snapshot','default_timeout_seconds':entry.get('timeout_seconds',60),'timeout_max_seconds':3600,'source_as_of':'unknown','cancellation':'driver_dependent','precision':'schema_dependent','remote_deployment_verified':False}
        value.append(item)
    return value


def temporary(suffix):
    folder=storage.catalog_path().parent/'connector-staging';folder.mkdir(parents=True,exist_ok=True)
    return folder/(uuid4().hex+suffix)


def pg_schema(description):
    types={16:pa.bool_(),20:pa.int64(),21:pa.int16(),23:pa.int32(),700:pa.float32(),701:pa.float64(),1700:pa.float64(),1082:pa.date32(),1114:pa.timestamp('us'),1184:pa.timestamp('us',tz='UTC'),25:pa.string(),1042:pa.string(),1043:pa.string(),2950:pa.string()}
    fields=[]
    for col in description:
        from .managed_sources import STRICT
        if STRICT.get() and col.type_code==1700: raise HTTPException(422,'관리형 SQL 갱신은 Decimal 정밀도를 손실하는 NUMERIC 열을 지원하지 않습니다. 승인된 비금융 view를 사용해 주세요.')
        if col.type_code not in types: raise HTTPException(422,'SQL 결과에 지원하지 않는 열 형식이 있습니다. 표의 열을 평면 스칼라 형식으로 변환해 주세요.')
        fields.append(pa.field(col.name,types[col.type_code]))
    if not fields or len({item.name for item in fields})!=len(fields): raise HTTPException(422,'SQL 테이블의 열 이름을 확인해 주세요.')
    return pa.schema(fields)


def pg_record(row,description):
    result={}
    for value,col in zip(row,description):
        if value is not None and col.type_code==1700: value=float(value)
        if value is not None and col.type_code==2950: value=str(value)
        if value is not None and col.type_code==1184: value=value.astimezone(timezone.utc)
        result[col.name]=value
    return result


def import_postgres(spec:dict):
    entry=source(spec['connection'],'postgres')
    if spec['table'] not in entry.get('tables',[]): raise HTTPException(403,'허용된 SQL 테이블을 선택해 주세요.')
    dsn=credential(entry,'dsn')
    schema,table=spec['table'].split('.',1)
    if not schema or not table: raise HTTPException(422,'스키마.테이블 형식을 사용해 주세요.')
    path=temporary('.parquet');writer=None
    timeout=int(spec.get('timeout_seconds',60))
    try:
        with psycopg.connect(dsn,connect_timeout=timeout) as conn:
            with conn.transaction():
                conn.execute('SET TRANSACTION READ ONLY')
                conn.execute("SELECT set_config('statement_timeout', %s, true)",(str(timeout*1000),))
                query=sql.SQL('SELECT * FROM {}.{}').format(sql.Identifier(schema),sql.Identifier(table))
                with conn.cursor() as probe:
                    probe.execute(query+sql.SQL(' LIMIT 0'))
                    arrow=pg_schema(probe.description)
                with conn.cursor(name='prism_connector_rows') as rows:
                    rows.execute(query)
                    width=len(arrow);batch_size=max(1,min(8192,100000//width))
                    writer=pq.ParquetWriter(path,arrow,compression='zstd')
                    count=0;limit=int(os.environ.get('PRISM_CONNECTOR_MAX_ROWS','100000000'))
                    while batch:=rows.fetchmany(batch_size):
                        count+=len(batch)
                        if count>limit: raise HTTPException(413,'SQL 가져오기 행 한도를 초과했습니다.')
                        writer.write_table(pa.Table.from_pylist([pg_record(row,rows.description) for row in batch],schema=arrow))
                        if path.stat().st_size>int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES',str(5*1024**3))): raise HTTPException(413,'SQL 스냅샷 크기 한도를 초과했습니다.')
                    if count==0: raise HTTPException(422,'SQL 테이블에 데이터 행이 없습니다.')
        writer.close();writer=None
        return imports.ingest(spec['name'],path,True)
    except HTTPException: raise
    except (psycopg.Error,pa.ArrowException,ValueError,OverflowError) as exc:
        raise HTTPException(422,'SQL 테이블을 가져오지 못했습니다. 연결 권한과 스칼라 열 자료형을 확인해 주세요.') from exc
    finally:
        if writer: writer.close()
        path.unlink(missing_ok=True)



SQL_KINDS={'mysql','mariadb','oracle','sqlserver','sqlite','duckdb','clickhouse','trino','snowflake'}
DIALECTS={'mysql':'mysql+pymysql','mariadb':'mysql+pymysql','oracle':'oracle+oracledb','sqlserver':'mssql+pyodbc','sqlite':'sqlite','duckdb':'duckdb','clickhouse':'clickhousedb','trino':'trino','snowflake':'snowflake'}

def relational_schema(columns):
    from sqlalchemy import types as t
    fields=[]
    for item in columns:
        name=item['name'];kind=item['type']
        if isinstance(kind,t.Boolean): typ=pa.bool_()
        elif isinstance(kind,t.SmallInteger): typ=pa.int16()
        elif isinstance(kind,t.BigInteger): typ=pa.uint64() if getattr(kind,'unsigned',False) else pa.int64()
        elif isinstance(kind,t.Integer): typ=pa.uint32() if getattr(kind,'unsigned',False) else pa.int32()
        elif isinstance(kind,t.Float): typ=pa.float64()
        elif isinstance(kind,t.Numeric):
            from .managed_sources import STRICT
            if STRICT.get(): raise HTTPException(422,'관리형 SQL 갱신은 Decimal 열을 지원하지 않습니다. 정밀도가 필요한 데이터는 가져올 수 없습니다.')
            typ=pa.float64()
        elif isinstance(kind,t.DateTime): typ=pa.timestamp('us',tz='UTC') if getattr(kind,'timezone',False) else pa.timestamp('us')
        elif isinstance(kind,t.Date): typ=pa.date32()
        elif isinstance(kind,(t.String,t.Text,t.Unicode,t.Uuid)): typ=pa.string()
        else: raise HTTPException(422,'SQL 결과에 지원하지 않는 열 형식이 있습니다. 평면 스칼라 열을 선택해 주세요.')
        fields.append(pa.field(name,typ))
    if not fields or len(set(field.name for field in fields))!=len(fields): raise HTTPException(422,'SQL 테이블의 열 이름을 확인해 주세요.')
    return pa.schema(fields)


def relational_record(row,schema):
    import datetime
    result={}
    for field,value in zip(schema,row):
        if value is not None:
            if pa.types.is_floating(field.type): value=float(value)
            elif pa.types.is_string(field.type): value=str(value)
            elif pa.types.is_timestamp(field.type) and field.type.tz and isinstance(value,datetime.datetime): value=value.astimezone(timezone.utc)
        result[field.name]=value
    return result


def import_relational(spec:dict):
    from sqlalchemy import create_engine,inspect,text
    from sqlalchemy.pool import NullPool
    entry=config().get(spec['connection'])
    if not entry or entry.get('kind') not in SQL_KINDS: raise HTTPException(422,'등록된 SQL 연결을 선택해 주세요.')
    source(spec['connection'],entry['kind'])
    if spec['table'] not in entry.get('tables',[]): raise HTTPException(403,'허용된 SQL 테이블을 선택해 주세요.')
    schema_name,table_name=spec['table'].split('.',1)
    if not schema_name or not table_name: raise HTTPException(422,'스키마.테이블 형식을 사용해 주세요.')
    path=temporary('.parquet');writer=None;engine=None;resources=ExitStack()
    try:
        timeout=int(spec.get('timeout_seconds',60))
        dialect=entry['kind']
        if dialect in {'sqlite','duckdb'}:
            from .features.connections.files import source_url
            url=resources.enter_context(source_url(entry))
        else:
            url=credential(entry,'dsn')
            if not url.startswith(DIALECTS[dialect]+'://'):raise HTTPException(503,'SQL connection driver mismatch.')
        from .features.connections.drivers import connection_args
        connect_args=connection_args(dialect,timeout)
        engine=create_engine(url,poolclass=NullPool,connect_args=connect_args)
        with engine.connect() as conn, ExitStack() as execution_resources:
            from .features.connections.drivers import execution_deadline
            execution_deadline(conn,dialect,timeout,execution_resources)
            from .features.connections.drivers import reflect_columns
            cols=reflect_columns(conn,dialect,table_name,schema_name)
            arrow=relational_schema(cols)
            preparer=engine.dialect.identifier_preparer
            query=text('SELECT * FROM '+preparer.quote_schema(schema_name)+'.'+preparer.quote(table_name))
            result=conn.execution_options(stream_results=True,yield_per=max(1,min(8192,100000//len(arrow)))).execute(query)
            if list(result.keys())!=arrow.names: raise HTTPException(409,'조회 도중 SQL 테이블 스키마가 변경되었습니다.')
            writer=pq.ParquetWriter(path,arrow,compression='zstd');count=0
            limit=int(os.environ.get('PRISM_CONNECTOR_MAX_ROWS','100000000'))
            max_bytes=int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES',str(5*1024**3)))
            batch_size=max(1,min(8192,100000//len(arrow)))
            while batch:=result.fetchmany(batch_size):
                count+=len(batch)
                if count>limit: raise HTTPException(413,'SQL 가져오기 행 한도를 초과했습니다.')
                writer.write_table(pa.Table.from_pylist([relational_record(row,arrow) for row in batch],schema=arrow))
                if path.stat().st_size>max_bytes: raise HTTPException(413,'SQL 스냅샷 크기 한도를 초과했습니다.')
            if count==0: raise HTTPException(422,'SQL 테이블에 데이터 행이 없습니다.')
        writer.close();writer=None
        return imports.ingest(spec['name'],path,True)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'SQL 테이블을 가져오지 못했습니다. 연결 권한·드라이버·열 자료형을 확인해 주세요.') from exc
    finally:
        if writer: writer.close()
        if engine: engine.dispose()
        resources.close()
        path.unlink(missing_ok=True)

@router.post('/sql')
def submit_sql(spec:SqlImport,idempotency_key:str|None=Header(default=None)):
    authorize_snapshot(spec,'connector_sql')
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_sql',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_sql',import_relational,spec.model_dump()),status_code=202)

def import_s3(spec:dict):
    entry=source(spec['connection'],'s3')
    prefix=entry.get('prefix','')
    key=PurePosixPath(spec['key'])
    if '%' in spec['key'] or '\\' in spec['key'] or any(ord(char)<32 for char in spec['key']): raise HTTPException(422,'객체 경로를 확인해 주세요.')
    if key.is_absolute() or '..' in key.parts or key.suffix.lower() not in FORMATS: raise HTTPException(422,'허용된 객체 키와 파일 형식을 선택해 주세요.')
    if not isinstance(prefix,str) or prefix.startswith('/') or '..' in PurePosixPath(prefix).parts: raise HTTPException(503,'S3 연결 설정을 확인해 주세요.')
    bucket=entry.get('bucket')
    if not isinstance(bucket,str) or not bucket: raise HTTPException(503,'S3 연결 버킷을 확인해 주세요.')
    full_key=prefix.rstrip('/')+'/'+str(key) if prefix else str(key)
    from botocore.config import Config
    timeout=int(spec.get('timeout_seconds',60))
    from .net_safety import check_s3_endpoint
    check_s3_endpoint(entry)
    client=boto3.client('s3',endpoint_url=entry.get('endpoint_url') or None,region_name=entry.get('region') or None,**aws_credentials(entry),config=Config(connect_timeout=timeout,read_timeout=timeout,retries={'max_attempts':3}))
    path=temporary(key.suffix.lower())
    try:
        head=client.head_object(Bucket=bucket,Key=full_key)
        size=head['ContentLength'];limit=int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES',str(5*1024**3)))
        if size>limit: raise HTTPException(413,'S3 객체 크기 한도를 초과했습니다.')
        args={'Bucket':bucket,'Key':full_key,'IfMatch':head['ETag']}
        if head.get('VersionId'): args['VersionId']=head['VersionId']
        body=client.get_object(**args)['Body'];copied=0
        try:
            with path.open('wb') as out:
                while chunk:=body.read(1024*1024):
                    copied+=len(chunk)
                    if copied>size or copied>limit: raise HTTPException(409,'S3 객체가 읽는 동안 변경되었습니다.')
                    out.write(chunk)
        finally: body.close()
        if copied!=size: raise HTTPException(409,'S3 객체가 읽는 동안 변경되었습니다.')
        return imports.ingest(spec['name'],path,True)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'S3 객체를 가져오지 못했습니다. 객체 키와 읽기 권한을 확인해 주세요.') from exc
    finally: path.unlink(missing_ok=True)



OBJECT_KINDS={'gcs','azure','https','sftp'}

def import_object(spec:dict):
    entry=config().get(spec['connection'])
    if not entry or entry.get('kind') not in OBJECT_KINDS: raise HTTPException(422,'등록된 객체 연결을 선택해 주세요.')
    kind=entry['kind'];source(spec['connection'],kind)
    from .features.connections.repository import require_cloud_access
    require_cloud_access(entry)
    key=PurePosixPath(spec['key'])
    if '%' in spec['key'] or '\\' in spec['key'] or any(ord(char)<32 for char in spec['key']): raise HTTPException(422,'객체 경로를 확인해 주세요.')
    if key.is_absolute() or '..' in key.parts or key.suffix.lower() not in FORMATS: raise HTTPException(422,'허용된 객체 경로와 파일 형식을 선택해 주세요.')
    prefix=entry.get('prefix','')
    if not isinstance(prefix,str) or prefix.startswith('/') or '..' in PurePosixPath(prefix).parts: raise HTTPException(503,'연결 경로 설정을 확인해 주세요.')
    full_key=prefix.rstrip('/')+'/'+str(key) if prefix else str(key)
    timeout=int(spec.get('timeout_seconds',60));limit=int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES',str(5*1024**3)))
    path=temporary(key.suffix.lower())
    try:
        if kind=='gcs':
            from google.cloud import storage as gcs
            client=gcs.Client();bucket=client.bucket(entry['bucket']);blob=bucket.blob(full_key)
            blob.reload(timeout=timeout)
            if blob.size is None or blob.size>limit: raise HTTPException(413,'객체 크기 한도를 초과했습니다.')
            with path.open('wb') as output: blob.download_to_file(output,if_generation_match=blob.generation,timeout=timeout)
            expected=blob.size
        elif kind=='azure':
            from azure.storage.blob import BlobServiceClient
            from azure.core import MatchConditions
            with BlobServiceClient.from_connection_string(credential(entry,'connection_string'),connection_timeout=timeout,read_timeout=timeout) as service:
                blob=service.get_blob_client(container=entry['container'],blob=full_key)
                props=blob.get_blob_properties(timeout=timeout);expected=props.size
                if expected>limit: raise HTTPException(413,'객체 크기 한도를 초과했습니다.')
                stream=blob.download_blob(etag=props.etag,match_condition=MatchConditions.IfNotModified,timeout=timeout)
                with path.open('wb') as output:
                    for chunk in stream.chunks():
                        output.write(chunk)
                        if output.tell()>limit: raise HTTPException(413,'객체 크기 한도를 초과했습니다.')
        elif kind=='https':
            import requests
            from urllib.parse import urlsplit,quote
            base=entry.get('base_url','')
            parts=urlsplit(base)
            if parts.scheme!='https' or not parts.hostname or parts.query or parts.fragment or parts.username or parts.password: raise HTTPException(503,'HTTPS 연결 설정을 확인해 주세요.')
            url=base.rstrip('/')+'/'+quote(full_key,safe='/')
            from .net_safety import safe_request
            with safe_request('GET',url,stream=True,timeout=timeout) as response:
                if response.status_code!=200: raise HTTPException(422,'HTTPS 객체를 읽을 수 없습니다.')
                with path.open('wb') as output:
                    for chunk in response.iter_content(1024*1024):
                        output.write(chunk)
                        if output.tell()>limit: raise HTTPException(413,'객체 크기 한도를 초과했습니다.')
                    expected=output.tell()
        else:
            import paramiko
            from posixpath import join
            ssh=paramiko.SSHClient();ssh.load_system_host_keys()
            if entry.get('known_hosts_path'): ssh.load_host_keys(entry['known_hosts_path'])
            ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
            try:
                ssh.connect(entry['host'],port=int(entry.get('port',SFTP_PORT)),username=entry['username'],password=credential(entry,'password'),timeout=timeout,auth_timeout=timeout,banner_timeout=timeout,look_for_keys=False,allow_agent=False)
                with ssh.open_sftp() as sftp:
                    allowed=sftp.normalize(join('/',entry.get('root',SFTP_ROOT).strip('/')))
                    remote=sftp.normalize(join(allowed,full_key))
                    if not remote.startswith(allowed.rstrip('/')+'/'): raise HTTPException(403,'허용된 SFTP 경로 밖의 파일입니다.')
                    before=sftp.stat(remote);expected=before.st_size
                    if expected>limit: raise HTTPException(413,'객체 크기 한도를 초과했습니다.')
                    with path.open('wb') as output: sftp.getfo(remote,output)
                    after=sftp.stat(remote)
                    if (after.st_size,after.st_mtime)!=(before.st_size,before.st_mtime): raise HTTPException(409,'SFTP 파일이 읽는 동안 변경되었습니다.')
            finally: ssh.close()
        if path.stat().st_size!=expected: raise HTTPException(409,'객체가 읽는 동안 변경되었습니다.')
        return imports.ingest(spec['name'],path,True)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'외부 객체를 가져오지 못했습니다. 연결 권한과 파일 경로를 확인해 주세요.') from exc
    finally:path.unlink(missing_ok=True)

@router.post('/object')
def submit_object(spec:S3Import,idempotency_key:str|None=Header(default=None)):
    authorize_snapshot(spec,'connector_object')
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_object',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_object',import_object,spec.model_dump()),status_code=202)
@router.post('/postgres')
def submit_postgres(spec:SqlImport,idempotency_key:str|None=Header(default=None)):
    authorize_snapshot(spec,'connector_postgres')
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_postgres',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_postgres',import_postgres,spec.model_dump()),status_code=202)

@router.post('/s3')
def submit_s3(spec:S3Import,idempotency_key:str|None=Header(default=None)):
    authorize_snapshot(spec,'connector_s3')
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_s3',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_s3',import_s3,spec.model_dump()),status_code=202)

@router.post('/table')
def submit_table(spec:SqlImport,idempotency_key:str|None=Header(default=None)):
    from .lake_connectors import import_table
    authorize_snapshot(spec,'connector_table')
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_table',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_table',import_table,spec.model_dump()),status_code=202)


def jdbc_schema(metadata):
    from datetime import date
    # java.sql.Types values shared by compliant JDBC drivers.
    mapping={-7:pa.bool_(),16:pa.bool_(),-6:pa.int8(),5:pa.int16(),4:pa.int32(),-5:pa.int64(),6:pa.float64(),7:pa.float32(),8:pa.float64(),2:pa.float64(),3:pa.float64(),1:pa.string(),12:pa.string(),-1:pa.string(),-9:pa.string(),-15:pa.string(),91:pa.date32(),93:pa.timestamp('us'),2014:pa.timestamp('us',tz='UTC')}
    fields=[];codes=[]
    for i in range(1,metadata.getColumnCount()+1):
        code=metadata.getColumnType(i)
        from .managed_sources import STRICT
        if STRICT.get() and code in {2,3}: raise HTTPException(422,'관리형 SQL 갱신은 Decimal 열을 지원하지 않습니다.')
        if code not in mapping: raise HTTPException(422,'JDBC 결과에 지원하지 않는 열 형식이 있습니다.')
        fields.append(pa.field(str(metadata.getColumnLabel(i)),mapping[code]));codes.append(code)
    if not fields or len({field.name for field in fields})!=len(fields): raise HTTPException(422,'JDBC 테이블의 열 이름을 확인해 주세요.')
    return pa.schema(fields),codes


def jdbc_row(result,codes,metadata):
    from datetime import date,datetime,timezone
    row={}
    for i,code in enumerate(codes,1):
        if code in {1,12,-1,-9,-15}: value=result.getString(i)
        elif code in {-7,16}: value=result.getBoolean(i)
        elif code in {-6,5,4,-5}: value=result.getLong(i)
        elif code in {6,7,8,2,3}: value=result.getDouble(i)
        elif code==91:
            raw=result.getDate(i);value=date.fromisoformat(str(raw)) if raw is not None else None
        else:
            raw=result.getTimestamp(i)
            value=(datetime.fromtimestamp(raw.getTime()/1000,timezone.utc) if code==2014 else datetime.fromisoformat(str(raw)[:26])) if raw is not None else None
        if result.wasNull(): value=None
        row[str(metadata.getColumnLabel(i))]=value
    return row


def import_jdbc(spec:dict):
    import jpype
    entry=source(spec['connection'],'jdbc')
    if spec['table'] not in entry.get('tables',[]): raise HTTPException(403,'허용된 JDBC 테이블을 선택해 주세요.')
    root=Path(os.environ.get('PRISM_JDBC_DRIVER_DIR','/app/jdbc-drivers')).resolve()
    jar=(root/entry.get('jar','')).resolve()
    if not jar.is_relative_to(root) or not jar.is_file() or jar.suffix.lower()!='.jar': raise HTTPException(503,'등록된 JDBC 드라이버 JAR를 찾을 수 없습니다.')
    driver=entry.get('driver_class','')
    if not isinstance(driver,str) or not re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+',driver): raise HTTPException(503,'JDBC 드라이버 클래스를 확인해 주세요.')
    jdbc_url=credential(entry,'jdbc_url');username=credential(entry,'username');password=credential(entry,'password')
    from .features.connections.jvm import ensure_jvm
    ensure_jvm(jar)
    path=temporary('.parquet');connection=None;statement=None;result=None;writer=None
    try:
        jpype.JClass(driver)
        manager=jpype.JClass('java.sql.DriverManager');timeout=int(spec.get('timeout_seconds',60))
        manager.setLoginTimeout(timeout)
        connection=manager.getConnection(jdbc_url,username,password);connection.setReadOnly(True)
        quote=str(connection.getMetaData().getIdentifierQuoteString()).strip()
        if not quote or len(quote)>2: raise HTTPException(422,'JDBC 식별자 인용 규칙을 확인해 주세요.')
        names=spec['table'].split('.',1)
        if len(names)!=2 or any(not name or quote in name for name in names): raise HTTPException(422,'스키마.테이블 형식을 사용해 주세요.')
        identifier='.'.join(quote+name+quote for name in names)
        statement=connection.createStatement();statement.setQueryTimeout(timeout)
        batch_size=8192;statement.setFetchSize(batch_size)
        result=statement.executeQuery('SELECT * FROM '+identifier)
        metadata=result.getMetaData();arrow,codes=jdbc_schema(metadata)
        batch_size=max(1,min(8192,100000//len(arrow)));writer=pq.ParquetWriter(path,arrow,compression='zstd')
        count=0;max_rows=int(os.environ.get('PRISM_CONNECTOR_MAX_ROWS','100000000'))
        max_bytes=int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES',str(5*1024**3)))
        while True:
            batch=[]
            for _ in range(batch_size):
                if not result.next(): break
                batch.append(jdbc_row(result,codes,metadata))
            if not batch: break
            count+=len(batch)
            if count>max_rows: raise HTTPException(413,'JDBC 가져오기 행 한도를 초과했습니다.')
            writer.write_table(pa.Table.from_pylist(batch,schema=arrow))
            if path.stat().st_size>max_bytes: raise HTTPException(413,'JDBC 스냅샷 크기 한도를 초과했습니다.')
        if count==0: raise HTTPException(422,'JDBC 테이블에 데이터 행이 없습니다.')
        writer.close();writer=None
        return imports.ingest(spec['name'],path,True)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'JDBC 테이블을 가져오지 못했습니다. 등록된 드라이버와 읽기 권한을 확인해 주세요.') from exc
    finally:
        if writer: writer.close()
        for item in (result,statement,connection):
            if item:
                try:item.close()
                except Exception:pass
        path.unlink(missing_ok=True)

@router.post('/jdbc')
def submit_jdbc(spec:SqlImport,idempotency_key:str|None=Header(default=None)):
    authorize_snapshot(spec,'connector_jdbc')
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_jdbc',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_jdbc',import_jdbc,spec.model_dump()),status_code=202)

# SQL datasets use the same registry and queue as table snapshots.
from .features.connections.query.spec import QuerySpec

@router.post('/query/test')
def test_query(spec:QuerySpec,idempotency_key:str|None=Header(default=None)):
    from .features.connections.query.execution import authorize,run
    authorize(spec)
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_query_preview',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_query_preview',run,spec.model_dump(),True),status_code=202)

@router.post('/query')
def submit_query(spec:QuerySpec,idempotency_key:str|None=Header(default=None)):
    from .features.connections.query.execution import authorize,run
    authorize(spec)
    if enabled():
        from .api.jobs import enqueue
        return enqueue('connector_query',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_query',run,spec.model_dump()),status_code=202)
