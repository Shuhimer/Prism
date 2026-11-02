"""Administrator-configured read-only external sources; materialize immutable datasets."""
import json
import os
import re
from datetime import timezone
from pathlib import Path, PurePosixPath
from uuid import uuid4
import boto3
import pyarrow as pa
import pyarrow.parquet as pq
import psycopg
from psycopg import sql
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Header
from fastapi.responses import JSONResponse
from . import imports, jobs, storage
from .cluster.context import enabled

router=APIRouter(prefix='/api/connectors',tags=['connectors'])
FORMATS={'.csv','.json','.jsonl','.ndjson','.parquet','.xlsx','.xls'}
ALIAS=re.compile(r'^[A-Za-z][A-Za-z0-9_-]{0,63}$')

class SqlImport(BaseModel):
    connection: str = Field(min_length=1,max_length=64)
    table: str = Field(min_length=3,max_length=255)
    name: str = Field(min_length=1,max_length=120)

class S3Import(BaseModel):
    connection: str = Field(min_length=1,max_length=64)
    key: str = Field(min_length=1,max_length=1024)
    name: str = Field(min_length=1,max_length=120)


def config():
    try: value=json.loads(os.environ.get('PRISM_EXTERNAL_CONNECTORS','{}'))
    except (TypeError,ValueError): raise RuntimeError('외부 연결 설정 JSON이 잘못되었습니다.') from None
    if not isinstance(value,dict): raise RuntimeError('외부 연결 설정 형식을 확인해 주세요.')
    for alias,entry in value.items():
        if not ALIAS.fullmatch(alias) or not isinstance(entry,dict) or entry.get('kind') not in {'postgres','s3'}: raise RuntimeError('외부 연결 이름 또는 형식을 확인해 주세요.')
    return value


def source(alias,kind):
    entry=config().get(alias)
    from .cluster.context import identity
    if entry and enabled() and identity().workspace not in entry.get('workspaces',[]): raise HTTPException(403,'이 워크스페이스에 허용되지 않은 연결입니다.')
    if not entry or entry.get('kind')!=kind: raise HTTPException(422,'등록된 연결을 선택해 주세요.')
    return entry

@router.get('')
def catalog():
    value=[]
    for alias,entry in config().items():
        item={'name':alias,'kind':entry['kind']}
        if enabled():
            from .cluster.context import identity
            if identity().workspace not in entry.get('workspaces',[]): continue
        if entry['kind']=='postgres': item['tables']=entry.get('tables',[])
        value.append(item)
    return value


def temporary(suffix):
    folder=storage.catalog_path().parent/'connector-staging';folder.mkdir(parents=True,exist_ok=True)
    return folder/(uuid4().hex+suffix)


def pg_schema(description):
    types={16:pa.bool_(),20:pa.int64(),21:pa.int16(),23:pa.int32(),700:pa.float32(),701:pa.float64(),1700:pa.float64(),1082:pa.date32(),1114:pa.timestamp('us'),1184:pa.timestamp('us',tz='UTC'),25:pa.string(),1042:pa.string(),1043:pa.string(),2950:pa.string()}
    fields=[]
    for col in description:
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
    env=entry.get('dsn_env')
    if not isinstance(env,str) or not env.startswith('PRISM_') or not os.environ.get(env): raise HTTPException(503,'SQL 연결 자격증명이 설정되지 않았습니다.')
    schema,table=spec['table'].split('.',1)
    if not schema or not table: raise HTTPException(422,'스키마.테이블 형식을 사용해 주세요.')
    path=temporary('.parquet');writer=None
    try:
        with psycopg.connect(os.environ[env],connect_timeout=10) as conn:
            with conn.transaction():
                conn.execute('SET TRANSACTION READ ONLY')
                conn.execute("SELECT set_config('statement_timeout', %s, true)",(str(min(3600000,int(os.environ.get('PRISM_CONNECTOR_QUERY_MS','600000')))),))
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


def import_s3(spec:dict):
    entry=source(spec['connection'],'s3')
    prefix=entry.get('prefix','')
    key=PurePosixPath(spec['key'])
    if key.is_absolute() or '..' in key.parts or key.suffix.lower() not in FORMATS: raise HTTPException(422,'허용된 객체 키와 파일 형식을 선택해 주세요.')
    if not isinstance(prefix,str) or prefix.startswith('/') or '..' in PurePosixPath(prefix).parts: raise HTTPException(503,'S3 연결 설정을 확인해 주세요.')
    bucket=entry.get('bucket')
    if not isinstance(bucket,str) or not bucket: raise HTTPException(503,'S3 연결 버킷을 확인해 주세요.')
    full_key=prefix.rstrip('/')+'/'+str(key) if prefix else str(key)
    client=boto3.client('s3',endpoint_url=entry.get('endpoint_url') or None,region_name=entry.get('region') or None)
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

@router.post('/postgres')
def submit_postgres(spec:SqlImport,idempotency_key:str|None=Header(default=None)):
    source(spec.connection,'postgres')
    if spec.table not in config()[spec.connection].get('tables',[]): raise HTTPException(403,'허용된 SQL 테이블을 선택해 주세요.')
    if enabled():
        from .main import enqueue
        return enqueue('connector_postgres',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_postgres',import_postgres,spec.model_dump()),status_code=202)

@router.post('/s3')
def submit_s3(spec:S3Import,idempotency_key:str|None=Header(default=None)):
    source(spec.connection,'s3')
    if enabled():
        from .main import enqueue
        return enqueue('connector_s3',{'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit('connector_s3',import_s3,spec.model_dump()),status_code=202)
