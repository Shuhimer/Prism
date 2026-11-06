"""Conditional, bounded S3 range reads shared by Polars and DuckDB.

Object authorization is bound before native worker threads run. Opaque handles
exist only inside a blob cache scope; no credential or object key enters SQL.
"""
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass,field
import io
import os
import re
from threading import RLock
from uuid import uuid4

from fastapi import HTTPException

_context=ContextVar('s3_range_scope',default=None)
_cache=OrderedDict()
_cache_bytes=0
_cache_lock=RLock()
_block_locks=[RLock() for _ in range(32)]


class Scope:
    def __init__(self):self.objects={};self.tokens={};self.active=True


@contextmanager
def scope():
    state=Scope();token=_context.set(state)
    try:yield state
    finally:
        state.active=False;state.objects.clear();state.tokens.clear();_context.reset(token)


@dataclass
class Object:
    owner: Scope
    client: object
    bucket: str
    key: str
    etag: str
    version: str | None
    size: int
    block_size: int
    metadata: object = None
    metadata_lock: object = field(default_factory=RLock)

    def check(self):
        if not self.owner.active:raise OSError('Object read scope has ended.')

    def block(self,index):
        global _cache_bytes
        self.check()
        origin=getattr(getattr(self.client,'meta',None),'endpoint_url',None) or os.environ.get('PRISM_S3_ENDPOINT','aws-default')
        key=(origin,self.bucket,self.key,self.etag,self.version,self.size,self.block_size,index)
        maximum=max(self.block_size,int(os.environ.get('PRISM_RANGE_CACHE_BYTES',str(64*1024**2))))
        with _block_locks[hash(key)%len(_block_locks)]:
            with _cache_lock:
                cached=_cache.get(key)
                if cached is not None:_cache.move_to_end(key);return cached
            start=index*self.block_size;end=min(self.size,start+self.block_size)-1
            request={'Bucket':self.bucket,'Key':self.key,'IfMatch':self.etag,'Range':f'bytes={start}-{end}'}
            if self.version:request['VersionId']=self.version
            try:
                response=self.client.get_object(**request)
            except Exception as exc:
                raise OSError('Unable to read the pinned object range.') from exc
            body=response['Body']
            try:
                if (response.get('ContentRange')!=f'bytes {start}-{end}/{self.size}' or
                    response.get('ContentLength')!=end-start+1 or response.get('ETag')!=self.etag or
                    self.version and response.get('VersionId')!=self.version):
                    raise OSError('Object range does not match the pinned snapshot.')
                data=body.read(end-start+2)
                if len(data)!=end-start+1:raise OSError('Object range length changed.')
            finally:body.close()
            self.check()
            with _cache_lock:
                while _cache and _cache_bytes+len(data)>maximum:
                    _,removed=_cache.popitem(last=False);_cache_bytes-=len(removed)
                _cache[key]=data;_cache_bytes+=len(data)
            return data


def bind(item):
    from . import blobs
    key=blobs.checked(item)
    owner=_context.get()
    if owner is None or not owner.active:raise RuntimeError('Object reads require a cache scope')
    identity=(key,item.get('version'),item['etag'],item['size'])
    if identity not in owner.tokens:
        token=uuid4().hex+'.parquet'
        block_size=max(65536,min(8*1024**2,int(os.environ.get('PRISM_RANGE_BLOCK_BYTES',str(1024**2)))))
        bound=Object(owner,blobs.client(),blobs.bucket(),key,item['etag'],item.get('version'),int(item['size']),block_size)
        owner.tokens[identity]=token;owner.objects[token]=bound
    token=owner.tokens[identity]
    return token,owner.objects[token]


class S3RangeFile(io.RawIOBase):
    def __init__(self,bound):super().__init__();self.bound=bound;self.position=0;self.lock=RLock()
    def readable(self):return True
    def seekable(self):return True
    def writable(self):return False
    def tell(self):return self.position
    def seek(self,offset,whence=io.SEEK_SET):
        with self.lock:
            self._checkClosed();self.bound.check()
            target=offset if whence==io.SEEK_SET else self.position+offset if whence==io.SEEK_CUR else self.bound.size+offset if whence==io.SEEK_END else -1
            if target<0:raise ValueError('Invalid seek position')
            self.position=target;return target
    def read(self,size=-1):
        with self.lock:
            self._checkClosed();self.bound.check()
            remaining=max(0,self.bound.size-self.position)
            size=remaining if size is None or size<0 else min(size,remaining)
            chunks=[]
            while size:
                index,offset=divmod(self.position,self.bound.block_size)
                block=self.bound.block(index);count=min(size,len(block)-offset)
                chunks.append(block[offset:offset+count]);self.position+=count;size-=count
            return b''.join(chunks)
    def readinto(self,buffer):
        data=self.read(len(buffer));buffer[:len(data)]=data;return len(data)


def footer(item):
    import pyarrow.parquet as pq
    _,bound=bind(item)
    with bound.metadata_lock:
        bound.check()
        if bound.metadata is None:
            with S3RangeFile(bound) as reader:
                file=pq.ParquetFile(reader)
                try:bound.metadata=file.metadata
                finally:file.close()
        return bound,bound.metadata


def row_count(item):
    """Exact physical-file count from its pinned Parquet footer, no column reads."""
    return footer(item)[1].num_rows


def parquet(item):
    """Project Parquet column chunks; evaluate pushed predicates as Polars Expr."""
    import polars as pl
    import pyarrow.parquet as pq
    from polars.io.plugins import register_io_source
    bound,metadata=footer(item)
    arrow_schema=metadata.schema.to_arrow_schema()
    schema=pl.from_arrow(arrow_schema.empty_table()).schema
    def batches(with_columns,predicate,n_rows,batch_size):
        projected=list(with_columns) if with_columns is not None else list(schema)
        needed=list(dict.fromkeys(projected+(predicate.meta.root_names() if predicate is not None else [])))
        # Bound decoded batch width; one row remains possible for very wide files.
        count=max(1,min(batch_size or 8192,100000//max(1,len(needed))))
        remaining=n_rows
        if remaining==0:return
        with S3RangeFile(bound) as reader:
            file=pq.ParquetFile(reader,metadata=metadata)
            try:
                for batch in file.iter_batches(batch_size=count,columns=needed,use_threads=False):
                    frame=pl.from_arrow(batch)
                    # Plugin n_rows bounds source rows BEFORE its predicate.
                    # A post-filter limit stays above the scan in the lazy plan.
                    if remaining is not None:
                        frame=frame.head(remaining);remaining-=frame.height
                    if predicate is not None:frame=frame.filter(predicate)
                    if frame.height:yield frame.select(projected)
                    if remaining is not None and remaining<=0:break
            finally:file.close()
    return register_io_source(batches,schema=schema,validate_schema=True,is_pure=True)


def url(item):return 'prismrange://'+bind(item)[0]


def filesystem():
    owner=_context.get()
    if owner is None:return None
    from fsspec import AbstractFileSystem
    class RangeFileSystem(AbstractFileSystem):
        protocol='prismrange'
        cachable=False
        def resolve(self,path):
            name=self._strip_protocol(path)
            if not owner.active or not re.fullmatch(r'[a-f0-9]{32}\.parquet',name) or name not in owner.objects:
                raise FileNotFoundError('Object handle is unavailable in this read scope.')
            return owner.objects[name]
        def _open(self,path,mode='rb',**kwargs):
            if mode!='rb':raise OSError('Object filesystem is read-only.')
            return S3RangeFile(self.resolve(path))
        def modified(self,path):
            from datetime import datetime,timezone
            self.resolve(path)
            return datetime(1970,1,1,tzinfo=timezone.utc)  # Stable handle metadata, not source freshness.
        def info(self,path,**kwargs):return {'name':self._strip_protocol(path),'size':self.resolve(path).size,'type':'file'}
        def glob(self,path,**kwargs):
            info=self.info(path)
            return {info['name']:info} if kwargs.get('detail') else [info['name']]
        def ls(self,path,detail=True,**kwargs):
            info=self.info(path);return [info] if detail else [info['name']]
    return RangeFileSystem(skip_instance_cache=True)
