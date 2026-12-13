"""SQLite metadata, immutable Parquet files, lazy relational definitions."""
import contextvars
from functools import wraps
import io
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager, ExitStack, nullcontext
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from .infrastructure.persistence.sqlite import connection as sqlite_connection

import pandas as pd
from fastapi import HTTPException

DB_PATH = Path(os.environ.get('DATA_VIZ_DATA_DIR', str(Path(__file__).resolve().parents[1] / '.local'))) / 'workspace.sqlite3'
_pins = contextvars.ContextVar('dataset_version_pins', default=None)


@contextmanager
def pin_scope(pins=None):
    token = _pins.set(dict(pins or {}))
    try: yield _pins.get()
    finally: _pins.reset(token)


def pinned_entry(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        if _pins.get() is not None: return function(*args, **kwargs)
        with pin_scope(): return function(*args, **kwargs)
    return wrapped


def resolve_identifier(identifier, *, dataset_reader=None):
    from . import managed_sources
    resolved, info = managed_sources.resolve(identifier, **({'dataset_reader': dataset_reader} if dataset_reader is not None else {}))
    pins = _pins.get()
    if info and pins is not None:
        resolved = pins.setdefault(identifier, resolved)
    return resolved


def capture_pins(value, *, include_context=True):
    pins = dict(_pins.get() or {}) if include_context else {}
    def visit(item, key=None):
        if hasattr(item, 'model_dump'): item=item.model_dump()
        if isinstance(item, dict):
            for k,v in item.items(): visit(v,k)
        elif isinstance(item, (list,tuple)):
            for v in item: visit(v,key)
        elif isinstance(item,str) and key in {'identifier','dataset_id','datasetId','left_id','right_id'}:
            resolved=resolve_identifier(item)
            if resolved!=item: pins[item]=resolved
    visit(value)
    return pins


_catalog = contextvars.ContextVar('catalog', default=None)
_metadata_profiles = contextvars.ContextVar('metadata_profiles', default=None)


def metadata_entry(function):
    """Share catalog metadata inside one synchronous operation."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        from .cluster.context import enabled
        current = _metadata_profiles.get()
        from threading import get_ident
        if current is not None and current['active'] and current['thread'] == get_ident():
            return function(*args, **kwargs)
        from .infrastructure.persistence.sqlite import reuse_connections
        state = {'thread': get_ident(), 'profiles': {}, 'active': True}
        token = _metadata_profiles.set(state)
        try:
            with (nullcontext() if enabled() else reuse_connections()):
                return function(*args, **kwargs)
        finally:
            state['active'] = False
            state['profiles'].clear()
            _metadata_profiles.reset(token)
    @wraps(function)
    def with_capabilities(*args, **kwargs):
        from .managed_sources import capability_scope
        with capability_scope():
            return wrapped(*args, **kwargs)
    return with_capabilities


def metadata_profile(identifier):
    """Request-only profile snapshot; revalidate visibility/dependencies on reuse."""
    from .cluster.context import enabled
    if enabled():
        return get(identifier)
    return _profile_snapshot(identifier, get)


def chart_profile(identifier):
    """Read only the statistics needed by chart plans and point sampling."""
    from .cluster.context import enabled
    if not enabled():
        return metadata_profile(identifier)
    return _profile_snapshot(identifier, _cluster_chart_profile)


def _cluster_chart_profile(identifier):
    return get(identifier, _chart_only=True)


def dimensions_profile(identifier):
    """Reuse the authorized schema and row count within the current operation."""
    return _profile_snapshot(identifier, _dataset_dimensions)


def _dataset_dimensions(identifier):
    return get(identifier, dimensions_only=True)


def _profile_snapshot(identifier, load):
    from threading import get_ident
    import pickle
    from .cluster.context import attempt, identity
    state = _metadata_profiles.get()
    if state is None or not state['active'] or state['thread'] != get_ident():
        return load(identifier)
    def cache_key():
        return (str(catalog_path().resolve()), identity(), attempt(), load, identifier, (_pins.get() or {}).get(identifier))
    key = cache_key()
    cache = state['profiles']
    if key not in cache:
        value = load(identifier)
        key = cache_key()
        # Only serialize the metadata object produced by the internal loader.
        cache[key] = pickle.dumps(value, protocol=5)
        return value
    from . import assets
    assets.visible('dataset', identifier)
    authorize_payload({'identifier': identifier})
    return pickle.loads(cache[key])


chart_entry = metadata_entry


def catalog_path(): return Path(_catalog.get() or DB_PATH)


@contextmanager
def use_catalog(path):
    token = _catalog.set(Path(path))
    try: yield
    finally: _catalog.reset(token)


_DATASET_SCHEMA = """CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL, rows INTEGER, columns INTEGER, content BLOB NOT NULL, definition TEXT, profile_json TEXT);
CREATE TABLE IF NOT EXISTS job_dataset_pins (job_id TEXT PRIMARY KEY,pins TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT, status TEXT, created_at TEXT, updated_at TEXT, result TEXT, error TEXT);"""


def _upgrade_dataset_columns(connection):
    existing = {row[1] for row in connection.execute('PRAGMA table_info(datasets)')}
    for column in ['definition', 'profile_json']:
        if column not in existing:
            connection.execute(f'ALTER TABLE datasets ADD COLUMN {column} TEXT')


@contextmanager
def connect():
    from .cluster.context import enabled
    if enabled(): raise RuntimeError("SQLite metadata is disabled in cluster mode")
    path = catalog_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite_connection(path) as connection:
        from .infrastructure.persistence.sqlite import ensure_schema
        ensure_schema(connection, 'datasets-v1', _DATASET_SCHEMA, _upgrade_dataset_columns)
        yield connection


def definition(identifier):
    identifier=resolve_identifier(identifier)
    from . import assets
    assets.visible('dataset',identifier)
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import dataset_row
        return dataset_row(identifier, projection='definition')['definition']
    with connect() as connection:
        row = connection.execute('SELECT definition, content FROM datasets WHERE id=?',(identifier,)).fetchone()
    if not row: raise HTTPException(404, '데이터셋이 없습니다.')
    return _local_definition(identifier, row)


def _local_definition(identifier, row):
    """Decode an authorized local row, including legacy blob migration."""
    if row[0]:
        result=json.loads(row[0])
        if 'external_files' in result:
            from .imports import checked_paths
            checked_paths(result)
        return result
    # Preserve old dataset IDs and dashboards while migrating the original blob store.
    folder = catalog_path().parent / 'files'
    folder.mkdir(exist_ok=True)
    path = folder / f'{identifier}.parquet'
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as temporary:
            temporary.write(row[1])
            staging=Path(temporary.name)
        staging.replace(path)
    result = {'kind':'file','path':str(path.relative_to(catalog_path().parent))}
    with connect() as connection:
        connection.execute('UPDATE datasets SET definition=?, content=? WHERE id=?',(json.dumps(result), b'', identifier))
    return result


@contextmanager
def _profile_parquet(definition):
    """Reuse one immutable Parquet reader for narrow fixed-width profile batches."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    with ExitStack() as resources:
        reader=None
        try:
            if 'object' in definition:
                from .cluster import ranged
                bound,metadata=ranged.footer(definition['object'])
                file=resources.enter_context(ranged.S3RangeFile(bound))
                reader=resources.enter_context(pq.ParquetFile(file,metadata=metadata))
            elif 'external_files' in definition:
                from .imports import checked_paths
                paths=checked_paths(definition)
                if len(paths)==1 and not definition.get('hive_partitioning'):
                    reader=resources.enter_context(pq.ParquetFile(paths[0]))
            elif 'path' in definition:
                path=(catalog_path().parent/definition['path']).resolve()
                if path.is_relative_to(catalog_path().parent.resolve()) and path.is_file():
                    reader=resources.enter_context(pq.ParquetFile(path))
        except (OSError,pa.ArrowException):
            pass
        yield reader


def _profile_batches(connection, sql, columns, approximate, reader):
    import duckdb
    from pyarrow import ArrowException
    from . import engine
    from .features.datasets.profile_numeric import needs_recovery, recover_chunk, summary_column
    from pyarrow.types import is_float32, is_float64, is_integer

    result_columns=[]; summary=[]
    items=list(columns.items())
    arrow_schema=reader.schema_arrow if reader is not None else None
    if arrow_schema is not None and (len(arrow_schema)!=len(columns) or set(arrow_schema.names)!=set(columns)):
        reader=None
    # Wide schemas remain valid without building an unbounded SQL expression
    # or aggregate state. Large and variable-width projections stay in SQL.
    for start in range(0,len(items),engine.PROFILE_BATCH_COLUMNS):
        chunk=items[start:start+engine.PROFILE_BATCH_COLUMNS]
        terms=[]
        source=f'({sql})'
        projected_types=[arrow_schema.field(name).type for name,_ in chunk] if reader is not None else []
        projected=bool(projected_types) and all(is_integer(dtype) or is_float32(dtype) or is_float64(dtype)
                                                for dtype in projected_types)
        if projected:
            try:
                batch=reader.read(columns=[name for name,_ in chunk],use_threads=False)
            except (OSError,ArrowException):
                projected=False
            else:
                connection.register('_prism_profile_batch',batch)
                source='_prism_profile_batch'
        for index,(name,dtype) in enumerate(chunk):
            col=engine.ident(name)
            distinct=f'approx_count_distinct({col})' if approximate else f'count(DISTINCT {col})'
            terms += [f'count(*)-count({col}) AS m{index}',f'{distinct} AS u{index}']
            if engine.numeric(dtype):
                val=engine.finite(name)
                terms += [f'count({val}) AS n{index}',f'avg({val}) AS a{index}',f'min({val}) AS l{index}',f'max({val}) AS h{index}', f'stddev_samp({val}) AS s{index}',
                          f'{"approx_quantile" if approximate else "quantile_cont"}({val},0.5) AS d{index}',
                          f'count(*) FILTER (WHERE {val} NOT IN (0,1)) AS b{index}',
                          (f'approx_count_distinct({val})' if approximate else f'count(DISTINCT {val})')+f' AS f{index}']
        recovery_sql=f'SELECT * FROM {source}' if projected else sql
        try:
            try:
                stats=engine.rows(connection,f'SELECT {",".join(terms)} FROM {source}')[0]
            except duckdb.OutOfRangeException:
                stats=recover_chunk(connection,recovery_sql,chunk,approximate)
            else:
                if needs_recovery(stats,chunk):
                    stats=recover_chunk(connection,recovery_sql,chunk,approximate)
        finally:
            if projected:
                connection.unregister('_prism_profile_batch')
        for index,(name,dtype) in enumerate(chunk):
            is_numeric=engine.numeric(dtype)
            result_columns.append({'name':name,'dtype':dtype,'numeric':is_numeric,'missing':stats[f'm{index}'],'unique':stats[f'u{index}'],'unique_approximate':approximate})
            if is_numeric: summary.append(summary_column(stats,index,name,approximate))
    return result_columns,summary


def profile_source(sql, *, definition=None):
    from . import engine
    with engine.session() as connection:
        # DESCRIBE emits one result row per column. Keep its chunks in schema
        # order even when the result spans multiple native vectors.
        connection.execute('SET preserve_insertion_order=true')
        columns = engine.schema(connection,sql)
        connection.execute('SET preserve_insertion_order=false')
        if not columns: raise HTTPException(422, '데이터에 열이 없습니다.')
        if any('[]' in dtype or dtype.startswith(('STRUCT','MAP','UNION')) for dtype in columns.values()):
            raise HTTPException(422, '중첩된 데이터 열은 지원하지 않습니다.')
        row_count = int(connection.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0])
        approximate = row_count > 100_000
        bounded_batches = row_count * engine.PROFILE_BATCH_COLUMNS <= engine.FIXED_PROFILE_BATCH_CELLS
        if bounded_batches and len(columns) >= engine.PROFILE_BATCH_COLUMNS:
            # Parallel scans can allocate duplicate distinct states for each
            # column even when each batch contains few rows.
            connection.execute('SET threads=1')
        project_parquet = (bounded_batches and definition is not None and definition['kind'] == 'file'
                           and len(columns) >= engine.WIDE_PROFILE_COLUMNS)
        with (_profile_parquet(definition) if project_parquet else nullcontext()) as reader:
            result_columns,summary=_profile_batches(connection,sql,columns,approximate,reader)
        selected,limit,preview_meta=engine.preview_window(columns)
        connection.execute('SET threads=1');connection.execute('SET preserve_insertion_order=true')
        preview=engine.rows(connection,f'SELECT {",".join(engine.ident(name) for name in selected)} FROM ({sql}) LIMIT {limit}',exact_decimals=True)
    return {'rows':row_count,'columns':result_columns,'summary':summary,'preview':preview,**preview_meta,'engine':'duckdb','profile_cached':True,'statistics_version':1}


def register(name, definition, identifier=None, *, result_key=None, allow_empty=False):
    from .cluster.context import enabled,attempt
    if enabled():
        from .cluster import repository,blobs
        job=attempt()
        if not job: raise RuntimeError('Cluster datasets must be created by workers')
        if result_key is not None:
            from uuid import uuid5, NAMESPACE_URL
            identifier=uuid5(NAMESPACE_URL, f'prism-result:{job.job_id}:{result_key}').hex
        else:
            identifier=job.result_id
        definition=dict(definition)
        if definition['kind']=='file' and 'path' in definition:
            path=catalog_path().parent/definition.pop('path')
            try: definition['object']=blobs.put(path)
            finally: path.unlink(missing_ok=True)
        repository.dataset_pending(identifier,name,definition)
        try:
            from . import execution
            data=execution.profile(identifier)
            from .features.datasets.quality import enrich
            data=enrich(data,definition,identifier)
            if data['rows']==0 and not allow_empty: raise HTTPException(422,'데이터 행이 없습니다.')
            repository.dataset_profile(identifier,data)
            return {'id':identifier,'name':name,'kind':definition['kind'],**data}
        except BaseException:
            repository.dataset_discard(identifier)
            raise
    identifier=identifier or uuid4().hex
    created=datetime.now(timezone.utc).isoformat()
    with connect() as connection:
        connection.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition) VALUES (?,?,?,?,?,?,?)',(identifier,name,created,0,0,b'',json.dumps(definition)))
        from . import managed_sources
        source_id=managed_sources.REGISTER_SOURCE.get()
        if source_id:
            # A candidate must never appear as an ordinary published import,
            # including the interval between profiling and schema validation.
            connection.execute('INSERT OR IGNORE INTO prism_managed_versions VALUES (?,?,?)',(managed_sources.identity().workspace,identifier,source_id))
    try:
        from . import engine
        from . import execution
        profile=execution.profile(identifier)
        from .features.datasets.quality import enrich
        profile=enrich(profile,definition,identifier)
        if profile['rows']==0 and definition['kind']=='file' and not allow_empty: raise HTTPException(422,'데이터 행이 없습니다.')
        with connect() as connection:
            connection.execute('UPDATE datasets SET rows=?,columns=?,profile_json=? WHERE id=?',(profile['rows'],len(profile['columns']),json.dumps(profile,ensure_ascii=False,allow_nan=False),identifier))
        return {'id':identifier,'name':name,'created_at':created,'kind':definition['kind'],**profile}
    except BaseException:
        with connect() as connection: connection.execute('DELETE FROM datasets WHERE id=?',(identifier,))
        raise


@contextmanager
def atomic_path(path):
    """Yield a sibling ``<name>.partial`` path and move it onto ``path`` only on success."""
    path=Path(path)
    partial=path.with_name(path.name+'.partial')
    try:
        yield partial
        os.replace(partial,path)
    finally:
        partial.unlink(missing_ok=True)


def save(name, frame):
    folder=catalog_path().parent/'files'
    folder.mkdir(parents=True,exist_ok=True)
    identifier=uuid4().hex
    path=folder/f'{identifier}.parquet'
    with atomic_path(path) as partial: frame.to_parquet(partial,index=False)
    try: return register(name,{'kind':'file','path':str(path.relative_to(catalog_path().parent))},identifier)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def numeric_profile(profile):
    from . import engine
    return {**profile,'columns':[{**column,'numeric':engine.numeric(column['dtype'])} for column in profile.get('columns',[])]}


def get(identifier, *, dimensions_only=False, _chart_only=False):
    from . import managed_sources,assets
    from .infrastructure.persistence.metadata_cache import profile_copy, table_dimensions
    assets.visible('dataset',identifier)
    resolved,managed=managed_sources.resolve(identifier)
    if managed:
        pins=_pins.get()
        if pins is not None: resolved=pins.setdefault(identifier,resolved)
        if dimensions_only:
            return get(resolved, dimensions_only=True)
        if _chart_only:
            return get(resolved, _chart_only=True)
        item=get(resolved)
        # Metadata describes the version actually selected by this request. A
        # concurrent pointer update must not label old profile data as new.
        managed={**managed,'current_version_id':resolved}
        return {**item,'id':identifier,'name':managed['name'],'managed_source':managed,'version_id':resolved}
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import dataset_row
        projection = 'chart' if _chart_only else 'dimensions' if dimensions_only else 'full'
        row=dataset_row(identifier, projection=projection)
        if row['definition']['kind'] in {'join','pivot'} or row['definition'].get('preparation'): authorize_payload({'identifier':identifier})
        profile=row['profile'] or {}
        if dimensions_only:
            return table_dimensions(profile)
        if _chart_only:
            return profile
        from .features.tables.preview import ensure_decimal_preview
        profile=ensure_decimal_preview(identifier,profile)
        return {'id':identifier,'name':row['name'],'created_at':row['created_at'].isoformat(),'kind':row['definition']['kind'],**numeric_profile(profile),'pinned_dependencies':row['definition'].get('pinned_dependencies',[]),'preparation':row['definition'].get('preparation')}
    with connect() as connection:
        row=connection.execute('SELECT name,created_at,profile_json,definition,content FROM datasets WHERE id=?',(identifier,)).fetchone()
    if not row: raise HTTPException(404,'데이터셋이 없습니다.')
    assets.visible('dataset',identifier)
    item=_local_definition(identifier,row[3:])
    if item['kind'] in {'join','pivot'} or item.get('preparation'): authorize_payload({'identifier':identifier})
    if row[2]:
        profile=profile_copy(row[2], dimensions_only=dimensions_only)
    else:
        from . import execution
        from .features.datasets.statistics import local_lock
        with local_lock(identifier):
            # Another request may have populated a completely missing legacy profile.
            with connect() as connection:
                current=connection.execute('SELECT profile_json FROM datasets WHERE id=?',(identifier,)).fetchone()
            if current and current[0]:profile=json.loads(current[0])
            else:
                profile=execution.profile(identifier)
                with connect() as connection: connection.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(profile,ensure_ascii=False,allow_nan=False),identifier))
        if dimensions_only:
            return table_dimensions(profile)
    if dimensions_only:
        return profile
    from .features.tables.preview import ensure_decimal_preview
    profile=ensure_decimal_preview(identifier,profile)
    return {'id':identifier,'name':row[0],'created_at':row[1],'kind':item['kind'],**numeric_profile(profile),'pinned_dependencies':item.get('pinned_dependencies',[]),'preparation':item.get('preparation')}


def _list_datasets():
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import datasets
        return datasets(include_catalog_definition=True)
    with connect() as connection:
        rows=connection.execute('SELECT id,name,created_at,rows,columns,definition FROM datasets WHERE profile_json IS NOT NULL OR definition IS NULL ORDER BY created_at DESC').fetchall()
    values=[]
    for row in rows:
        item=json.loads(row[5]) if row[5] else None
        values.append({'id':row[0],'name':row[1],'created_at':row[2],'rows':row[3],'column_count':row[4],
                       'kind':item.get('kind','file') if isinstance(item,dict) else 'file','_catalog_definition':item})
    return values


def load(identifier, max_rows=100_000):
    """Compatibility helper for explicitly bounded in-memory model fitting."""
    item=get(identifier)
    if item['rows']>max_rows: raise HTTPException(422,'이 분석은 전체 데이터를 메모리에 적재하지 않습니다. 표본 모드를 선택해 주세요.')
    from . import engine
    with engine.session() as connection: frame=connection.execute(engine.source(identifier)+f' LIMIT {int(max_rows)}').fetchdf()
    return item['name'],item['created_at'],frame


def list_datasets():
    from .managed_sources import capability_scope
    with capability_scope():
        return _list_visible_datasets()


def _list_visible_datasets():
    from . import managed_sources
    values=_list_datasets()
    with managed_sources.connection(readonly=True) as conn:
        rows=managed_sources.execute(conn,'SELECT version_id FROM prism_managed_versions WHERE workspace=?',(managed_sources.identity().workspace,)).fetchall()
    hidden={row['version_id'] for row in rows}
    visible=[]
    from . import assets,accounts
    with accounts.connection() as conn:
        hidden.update(r['asset_id'] for r in assets.execute(conn,"SELECT asset_id FROM prism_asset_trash WHERE workspace=? AND kind='dataset'",(managed_sources.identity().workspace,)).fetchall())
    for value in values:
        if value['id'] in hidden: continue
        try: authorize_payload({'identifier':value['id']})
        except HTTPException: continue
        visible.append(value)
    values=visible
    for managed in managed_sources.listing():
        if managed['current_version_id']:
            item=get(managed['id'])
            values.append({'id':item['id'],'name':item['name'],'created_at':item['created_at'],'rows':item['rows'],'column_count':len(item['columns']),'kind':'file','managed_source':item['managed_source'],'version_id':item['version_id']})
    from .dataset_catalog import enrich
    return enrich(values)


def authorize_payload(payload):
    """Revalidate persisted job references, including frozen derived parents."""
    identifiers=set()
    def visit(value,key=None):
        if isinstance(value,dict):
            for k,v in value.items():
                if k=='_dataset_pins': identifiers.update(v);identifiers.update(v.values())
                else: visit(v,k)
        elif isinstance(value,(list,tuple)):
            for item in value: visit(item,key)
        elif isinstance(value,str) and key in {'identifier','dataset_id','datasetId','left_id','right_id'}: identifiers.add(value)
    visit(payload)
    seen=set()
    def authorize(identifier):
        if identifier in seen: return
        seen.add(identifier)
        if len(seen)>100: raise HTTPException(422,'데이터 의존성이 너무 깊습니다.')
        item=definition(identifier)
        if item['kind']=='join': authorize(item['left_id']);authorize(item['right_id'])
        if item['kind']=='pivot': authorize(item['source_id'])
        if item.get('preparation'):
            authorize(item['preparation']['source_version'])
            for version in item['preparation'].get('source_versions',[]): authorize(version)
    for identifier in identifiers: authorize(identifier)
