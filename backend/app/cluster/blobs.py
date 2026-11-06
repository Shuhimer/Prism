"""Immutable S3 objects with a bounded, process-safe, pod-local read cache."""
import hashlib
import fcntl
import os
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path, PurePosixPath
from uuid import uuid4
import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from fastapi import HTTPException
from filelock import FileLock, Timeout
from .context import identity

_pins=ContextVar('blob_pins',default=None)


def prefix(): return 'workspaces/'+hashlib.sha256(identity().workspace.encode()).hexdigest()+'/'
def bucket(): return os.environ['PRISM_S3_BUCKET']


@lru_cache(maxsize=4)
def client(public=False,timeout_seconds=None):
    return boto3.client('s3',endpoint_url=os.environ.get('PRISM_S3_PUBLIC_ENDPOINT' if public else 'PRISM_S3_ENDPOINT') or None,
        config=Config(signature_version='s3v4',connect_timeout=timeout_seconds or 5,read_timeout=timeout_seconds or 60,retries={'max_attempts':0 if timeout_seconds else 3},s3={'addressing_style':os.environ.get('PRISM_S3_ADDRESSING_STYLE','auto')}))


def checked(item):
    key=item['key']
    if not key.startswith(prefix()) or '..' in PurePosixPath(key).parts: raise HTTPException(403,'허용되지 않는 데이터 경로입니다.')
    return key


def put(path,category='data'):
    path=Path(path);digest=hashlib.sha256()
    with path.open('rb') as stream:
        while chunk:=stream.read(1024*1024): digest.update(chunk)
    key=prefix()+category+'/'+uuid4().hex+path.suffix.lower()
    client().upload_file(str(path),bucket(),key,Config=TransferConfig(max_concurrency=2,multipart_chunksize=16*1024**2))
    head=client().head_object(Bucket=bucket(),Key=key)
    return {'key':key,'size':head['ContentLength'],'etag':head['ETag'],'version':head.get('VersionId'),'sha256':digest.hexdigest()}


@contextmanager
def cache_scope():
    from .ranged import scope as range_scope
    with ExitStack() as stack:
        stack.enter_context(range_scope())
        token=_pins.set((stack,set()))
        try: yield
        finally: _pins.reset(token)


def local(item):
    key=checked(item)
    pins=_pins.get()
    if pins is None: raise RuntimeError('Object reads require a cache scope')
    root=Path(os.environ['DATA_VIZ_DATA_DIR'])/'cache';root.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256((key+str(item.get('version'))+item['etag']).encode()).hexdigest()
    path=root/(digest+PurePosixPath(key).suffix)
    # Serialize only downloads of the same immutable object. Allocation and
    # publication stay atomic, but network I/O never holds the global lock.
    with FileLock(str(path)+'.download.lock'):
        reservation=Path(str(path)+'.reserve')
        staging=Path(str(path)+'.partial')
        with FileLock(str(root/'allocation.lock')):
            # A crashed downloader leaves its reservation behind. Nonblocking
            # object locks distinguish abandoned reservations from active ones.
            for abandoned in root.glob('*.reserve'):
                if abandoned == reservation: continue
                target=Path(str(abandoned)[:-len('.reserve')])
                try:
                    with FileLock(str(target)+'.download.lock',timeout=0):
                        abandoned.unlink(missing_ok=True)
                        Path(str(target)+'.partial').unlink(missing_ok=True)
                except Timeout: pass
            reservation.unlink(missing_ok=True)
            staging.unlink(missing_ok=True)
            if str(path) not in pins[1]:
                pin=open(str(path)+'.pin','a+b')
                fcntl.flock(pin,fcntl.LOCK_SH)
                pins[0].callback(pin.close);pins[1].add(str(path))
            if path.exists(): path.touch();return path
            limit=int(os.environ.get('PRISM_CACHE_BYTES',str(8*1024**3)))
            used=sum(p.stat().st_size for p in root.iterdir() if p.is_file() and not p.name.endswith(('.lock','.pin','.partial','.reserve')))
            used+=sum(int(p.read_text()) for p in root.glob('*.reserve'))
            for candidate in sorted((p for p in root.iterdir() if p.is_file() and p.suffix in {'.parquet','.csv','.json','.jsonl','.ndjson','.xlsx','.xls','.sqlite','.duckdb'}),key=lambda p:p.stat().st_mtime):
                if used+item['size']<=limit: break
                if str(candidate) in pins[1]: continue
                try:
                    with open(str(candidate)+'.pin','a+b') as pin:
                        fcntl.flock(pin,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        size=candidate.stat().st_size;candidate.unlink();used-=size
                except BlockingIOError: continue
            if used+item['size']>limit: raise HTTPException(507,'작업 데이터가 pod 캐시 한도를 초과했습니다. 캐시 용량을 늘려 주세요.')
            reservation.write_text(str(item['size']))
        response=None
        try:
            request={'Bucket':bucket(),'Key':key,'IfMatch':item['etag']}
            if item.get('version'): request['VersionId']=item['version']
            response=client().get_object(**request)
            size=0;digest_check=hashlib.sha256()
            with staging.open('wb') as out:
                for chunk in response['Body'].iter_chunks(1024*1024):
                    size+=len(chunk)
                    if size>item['size']: raise HTTPException(409,'S3 스냅샷 크기가 변경되었습니다.')
                    out.write(chunk);digest_check.update(chunk)
            if size!=item['size'] or (item.get('sha256') and digest_check.hexdigest()!=item['sha256']): raise HTTPException(409,'S3 스냅샷이 변경되었습니다.')
            with FileLock(str(root/'allocation.lock')):
                staging.replace(path)
                reservation.unlink(missing_ok=True)
        finally:
            try:
                if response is not None: response['Body'].close()
            finally:
                with FileLock(str(root/'allocation.lock')):
                    staging.unlink(missing_ok=True)
                    reservation.unlink(missing_ok=True)

    return path


def signed(item,filename):
    key=checked(item)
    # RFC 5987, never interpolate an untrusted filename into raw HTTP headers.
    from urllib.parse import quote
    args={'Bucket':bucket(),'Key':key,'ResponseContentDisposition':"attachment; filename*=UTF-8''"+quote(filename,safe='')}
    if item.get('version'): args['VersionId']=item['version']
    return client(True).generate_presigned_url('get_object',Params=args,ExpiresIn=300)


def ready(): client().head_bucket(Bucket=bucket());return True


def inbox(relative):
    path=PurePosixPath(relative)
    if path.is_absolute() or '..' in path.parts or not path.suffix.lower() in {'.parquet','.csv','.json','.jsonl','.ndjson','.xlsx','.xls'}:
        raise HTTPException(422,'워크스페이스 S3 inbox 안의 파일을 지정해 주세요.')
    key=prefix()+'inbox/'+str(path)
    try: head=client().head_object(Bucket=bucket(),Key=key)
    except Exception as exc: raise HTTPException(422,'S3 inbox 파일을 찾을 수 없습니다.') from exc
    return {'key':key,'size':head['ContentLength'],'etag':head['ETag'],'version':head.get('VersionId'),'sha256':head.get('Metadata',{}).get('sha256','')}


def stage_upload(filename,stream):
    name=Path(filename or 'data.csv').name;suffix=Path(name).suffix.lower()
    if suffix not in {'.csv','.json','.jsonl','.ndjson','.parquet','.xlsx','.xls'}: raise HTTPException(422,'CSV, JSON, Parquet, Excel 파일을 선택해 주세요.')
    digest=hashlib.sha256();size=0;limit=int(os.environ.get('DATA_VIZ_MAX_UPLOAD_BYTES',str(5*1024**3)))
    stream.seek(0)
    while chunk:=stream.read(1024*1024):
        size+=len(chunk)
        if size>limit: raise HTTPException(413,'업로드 제한을 초과했습니다. S3 inbox 가져오기를 사용해 주세요.')
        digest.update(chunk)
    stream.seek(0);key=prefix()+'uploads/'+uuid4().hex+suffix
    client().upload_fileobj(stream,bucket(),key,Config=TransferConfig(max_concurrency=2,multipart_chunksize=16*1024**2))
    head=client().head_object(Bucket=bucket(),Key=key)
    return name,{'key':key,'size':size,'etag':head['ETag'],'version':head.get('VersionId'),'sha256':digest.hexdigest()}
