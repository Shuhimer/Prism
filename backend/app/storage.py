"""SQLite metadata, immutable Parquet files, lazy relational definitions."""
import contextvars
import io
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
from fastapi import HTTPException

DB_PATH = Path(os.environ.get('DATA_VIZ_DATA_DIR', str(Path(__file__).resolve().parents[1] / '.local'))) / 'workspace.sqlite3'
_catalog = contextvars.ContextVar('catalog', default=None)


def catalog_path(): return Path(_catalog.get() or DB_PATH)


@contextmanager
def use_catalog(path):
    token = _catalog.set(Path(path))
    try: yield
    finally: _catalog.reset(token)


def connect():
    from .cluster.context import enabled
    if enabled(): raise RuntimeError("SQLite metadata is disabled in cluster mode")
    path = catalog_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.execute('CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL, rows INTEGER, columns INTEGER, content BLOB NOT NULL, definition TEXT, profile_json TEXT)')
    existing = {row[1] for row in connection.execute('PRAGMA table_info(datasets)')}
    for column in ['definition','profile_json']:
        if column not in existing:
            try: connection.execute(f'ALTER TABLE datasets ADD COLUMN {column} TEXT')
            except sqlite3.OperationalError as exc:
                if 'duplicate column' not in str(exc): raise
    connection.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT, status TEXT, created_at TEXT, updated_at TEXT, result TEXT, error TEXT)')
    return connection


def definition(identifier):
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import dataset_row
        return dataset_row(identifier)["definition"]
    with connect() as connection:
        row = connection.execute('SELECT definition, content FROM datasets WHERE id=?',(identifier,)).fetchone()
    if not row: raise HTTPException(404, '데이터셋이 없습니다.')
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


def profile_source(sql):
    from . import engine
    with engine.session() as connection:
        columns = engine.schema(connection,sql)
        if not columns: raise HTTPException(422, '데이터에 열이 없습니다.')
        if any('[]' in dtype or dtype.startswith(('STRUCT','MAP','UNION')) for dtype in columns.values()):
            raise HTTPException(422, '중첩된 데이터 열은 지원하지 않습니다.')
        row_count = int(connection.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0])
        approximate = row_count > 100_000
        result_columns=[]; summary=[]
        items=list(columns.items())
        # Each plan contains at most 32 columns' aggregates. Wide schemas remain
        # valid without building an unbounded SQL expression or aggregate state.
        for start in range(0,len(items),engine.PROFILE_BATCH_COLUMNS):
            chunk=items[start:start+engine.PROFILE_BATCH_COLUMNS]
            terms=[]
            for index,(name,dtype) in enumerate(chunk):
                col=engine.ident(name)
                distinct=f'approx_count_distinct({col})' if approximate else f'count(DISTINCT {col})'
                terms += [f'count(*)-count({col}) AS m{index}',f'{distinct} AS u{index}']
                if engine.numeric(dtype):
                    val=engine.finite(name)
                    terms += [f'count({val}) AS n{index}',f'avg({val}) AS a{index}',f'min({val}) AS l{index}',f'max({val}) AS h{index}']
            stats=engine.rows(connection,f'SELECT {",".join(terms)} FROM ({sql})')[0]
            for index,(name,dtype) in enumerate(chunk):
                is_numeric=engine.numeric(dtype)
                result_columns.append({'name':name,'dtype':dtype,'numeric':is_numeric,'missing':stats[f'm{index}'],'unique':stats[f'u{index}'],'unique_approximate':approximate})
                if is_numeric: summary.append({'column':name,'count':stats[f'n{index}'],'mean':stats[f'a{index}'],'min':stats[f'l{index}'],'max':stats[f'h{index}']})
        selected,limit,preview_meta=engine.preview_window(columns)
        connection.execute('SET threads=1');connection.execute('SET preserve_insertion_order=true')
        preview=engine.rows(connection,f'SELECT {",".join(engine.ident(name) for name in selected)} FROM ({sql}) LIMIT {limit}')
    return {'rows':row_count,'columns':result_columns,'summary':summary,'preview':preview,**preview_meta,'engine':'duckdb','profile_cached':True}


def register(name, definition, identifier=None, *, result_key=None):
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
            if data['rows']==0: raise HTTPException(422,'데이터 행이 없습니다.')
            repository.dataset_profile(identifier,data)
            return {'id':identifier,'name':name,'kind':definition['kind'],**data}
        except BaseException:
            repository.dataset_discard(identifier)
            raise
    identifier=identifier or uuid4().hex
    created=datetime.now(timezone.utc).isoformat()
    with connect() as connection:
        connection.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition) VALUES (?,?,?,?,?,?,?)',(identifier,name,created,0,0,b'',json.dumps(definition)))
    try:
        from . import engine
        from . import execution
        profile=execution.profile(identifier)
        if profile['rows']==0 and definition['kind']=='file': raise HTTPException(422,'데이터 행이 없습니다.')
        with connect() as connection:
            connection.execute('UPDATE datasets SET rows=?,columns=?,profile_json=? WHERE id=?',(profile['rows'],len(profile['columns']),json.dumps(profile,ensure_ascii=False,allow_nan=False),identifier))
        return {'id':identifier,'name':name,'created_at':created,'kind':definition['kind'],**profile}
    except BaseException:
        with connect() as connection: connection.execute('DELETE FROM datasets WHERE id=?',(identifier,))
        raise


def save(name, frame):
    folder=catalog_path().parent/'files'
    folder.mkdir(parents=True,exist_ok=True)
    identifier=uuid4().hex
    path=folder/f'{identifier}.parquet'
    frame.to_parquet(path,index=False)
    try: return register(name,{'kind':'file','path':str(path.relative_to(catalog_path().parent))},identifier)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def get(identifier):
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import dataset_row
        row=dataset_row(identifier)
        return {'id':identifier,'name':row['name'],'created_at':row['created_at'].isoformat(),'kind':row['definition']['kind'],**(row['profile'] or {})}
    with connect() as connection:
        row=connection.execute('SELECT name,created_at,profile_json FROM datasets WHERE id=?',(identifier,)).fetchone()
    if not row: raise HTTPException(404,'데이터셋이 없습니다.')
    item=definition(identifier)
    if row[2]: profile=json.loads(row[2])
    else:
        from . import engine
        from . import execution
        profile=execution.profile(identifier)
        with connect() as connection: connection.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(profile,ensure_ascii=False,allow_nan=False),identifier))
    return {'id':identifier,'name':row[0],'created_at':row[1],'kind':item['kind'],**profile}


def list_datasets():
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import datasets
        return datasets()
    with connect() as connection:
        rows=connection.execute('SELECT id,name,created_at,rows,columns,definition FROM datasets WHERE profile_json IS NOT NULL OR definition IS NULL ORDER BY created_at DESC').fetchall()
    return [{'id':r[0],'name':r[1],'created_at':r[2],'rows':r[3],'column_count':r[4],'kind':json.loads(r[5])['kind'] if r[5] else 'file'} for r in rows]


def load(identifier, max_rows=100_000):
    """Compatibility helper for explicitly bounded in-memory model fitting."""
    item=get(identifier)
    if item['rows']>max_rows: raise HTTPException(422,'이 분석은 전체 데이터를 메모리에 적재하지 않습니다. 표본 모드를 선택해 주세요.')
    from . import engine
    with engine.session() as connection: frame=connection.execute(engine.source(identifier)+f' LIMIT {int(max_rows)}').fetchdf()
    return item['name'],item['created_at'],frame
