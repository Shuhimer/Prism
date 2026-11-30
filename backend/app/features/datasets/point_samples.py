"""Bounded persisted point samples and exact density grids for one immutable, filtered file population.

This is not a global sample to filter later: each filter population is sampled
independently. Full raw points, virtual inputs and relationship filters bypass reuse.
"""
from contextlib import contextmanager,ExitStack
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock

from ... import storage

VERSION=3
_locks=[RLock() for _ in range(33)]


@contextmanager
def locked(folder,slot):
    import fcntl
    with _locks[slot]:
        with (folder/f'.lock-{slot}').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            try:yield
            finally:fcntl.flock(lock,fcntl.LOCK_UN)


def limits():
    total=max(0,int(os.environ.get('PRISM_POINT_CACHE_BYTES',str(64*1024**2))))
    return total,min(total,max(0,int(os.environ.get('PRISM_POINT_CACHE_ITEM_BYTES',str(8*1024**2)))))


def location(identifier,config,implementation):
    if config.related_filters:return None
    if config.kind=='density2d':
        if implementation!='extended' or config.metric:return None
    elif config.kind not in {'scatter','bubble'} or config.point_mode!='sample':
        return None
    # Authorization includes prepared-file dependencies, managed-source access,
    # workspace membership and asset visibility, on both misses and hits.
    profile=storage.chart_profile(identifier)
    definition=storage.definition(identifier)
    if definition.get('kind')!='file' or definition.get('external_files'):return None
    from ...cluster.context import identity
    from ..visualization.point_budget import budget
    from ..visualization.contracts import validate,extended
    columns={c['name']:c['dtype'] for c in profile['columns']}
    validate(config,columns)
    # The extended implementation has its own entry: do not store it twice.
    if implementation!='extended' and extended(config,columns):return None
    return snapshot_location(
        config, implementation, cap=config.bins if config.kind=='density2d' else budget(config), workspace=identity().workspace,
        catalog=storage.catalog_path(), physical=storage.resolve_identifier(identifier), definition=definition,
    )


def snapshot_location(config, implementation, *, cap, workspace, catalog: Path, physical, definition):
    """Build a cache key from an already authorized snapshot and validated chart."""
    excluded={'title','color','presentation'}
    if config.include_selections:excluded.add('preview_only')
    settings=config.model_dump_json(exclude=excluded)
    key={'version':VERSION,'workspace':workspace,'catalog':str(catalog.resolve()),
         'physical':physical,'definition':definition,'cap':cap,'implementation':implementation}
    digest=hashlib.sha256(json.dumps(key,sort_keys=True,ensure_ascii=False).encode()+b'\0'+settings.encode()).hexdigest()
    return catalog.parent/'point-samples',digest


def read(path,maximum):
    try:
        if path.stat().st_size>maximum:return None
        result=json.loads(path.read_bytes())
        if not isinstance(result,dict) or result.get('_point_cache_version')!=VERSION:return None
        result.pop('_point_cache_version')
        os.utime(path,None)
        return result
    except (OSError,ValueError):return None


def publish(folder,path,result,total,maximum):
    encoded=json.dumps({**result,'_point_cache_version':VERSION},ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    if len(encoded)>maximum:return
    temporary=None
    try:
        # Only bounded disk publication is serialized, never scans or encoding.
        # Pending files are created under this lock, so leftovers cannot be live.
        with locked(folder,32):
            for pending in folder.glob('.pending-*'):pending.unlink(missing_ok=True)
            entries=[]
            for item in folder.glob('*.json'):
                try:
                    stat=item.stat();entries.append((stat.st_mtime,item,stat.st_size))
                except FileNotFoundError:pass
            used=sum(size for _,_,size in entries)
            remaining=len(entries)
            for _,item,size in sorted(entries):
                if used+len(encoded)<=total and remaining<256:break
                item.unlink(missing_ok=True);used-=size;remaining-=1
            with NamedTemporaryFile(dir=folder,prefix='.pending-',delete=False) as handle:
                temporary=Path(handle.name);handle.write(encoded)
            temporary.replace(path)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)


def cached(implementation):
    def decorate(function):
        @wraps(function)
        @storage.pinned_entry
        def wrapper(identifier,config):
            total,maximum=limits()
            where=location(identifier,config,implementation) if maximum else None
            if where is None:return function(identifier,config)
            folder,key=where
            try:folder.mkdir(parents=True,exist_ok=True)
            except OSError:return function(identifier,config)
            # Coalesce only matching stripes, including across local workers.
            with ExitStack() as resources:
                try:resources.enter_context(locked(folder,int(key[:8],16)%32))
                except OSError:return function(identifier,config)
                path=folder/(key+'.json')
                result=read(path,maximum)
                if result is not None:return result
                result=function(identifier,config)
                try:publish(folder,path,result,total,maximum)
                except (OSError,ValueError):pass  # Cache availability cannot fail a chart.
                return result
        return wrapper
    return decorate
