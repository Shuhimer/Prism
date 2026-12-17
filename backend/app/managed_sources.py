"""Managed SQL snapshots with durable logical identity and fenced publication.

Full refresh is default; integer-cursor append-only extraction is an opt-in pilot.
No CDC, direct query, source-as-of or freshness SLA is implied.
"""
import contextvars
import hashlib
import json
import logging
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from time import monotonic
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from .infrastructure.persistence.sqlite import ensure_schema
from . import storage
from .cluster.context import identity, enabled, attempt, scope

router = APIRouter(prefix='/api/managed-sources', tags=['managed-sources'])
STRICT = contextvars.ContextVar('managed_sql_strict', default=False)
REGISTER_SOURCE = contextvars.ContextVar('managed_register_source', default=None)
ERROR = 'SQL 전체 갱신을 완료하지 못했습니다. 연결 권한·자료형·스키마와 서버 상태를 확인해 주세요.'


def now(): return datetime.now(timezone.utc).isoformat()


def migrate(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS prism_managed_sources (
      workspace TEXT NOT NULL,id TEXT NOT NULL,state JSONB NOT NULL,PRIMARY KEY(workspace,id));
      CREATE TABLE IF NOT EXISTS prism_managed_versions (
      workspace TEXT NOT NULL,version_id TEXT NOT NULL,source_id TEXT NOT NULL,PRIMARY KEY(workspace,version_id));
      CREATE TABLE IF NOT EXISTS prism_source_admission (
      resource TEXT PRIMARY KEY,workspace TEXT NOT NULL,source_id TEXT NOT NULL,job_id TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS prism_source_audit (
      id TEXT PRIMARY KEY,workspace TEXT NOT NULL,source_id TEXT NOT NULL,actor TEXT NOT NULL,
      event TEXT NOT NULL,job_id TEXT,created_at TEXT NOT NULL);''')


LOCAL_SCHEMA = '''CREATE TABLE IF NOT EXISTS prism_managed_sources (
      workspace TEXT NOT NULL,id TEXT NOT NULL,state TEXT NOT NULL,PRIMARY KEY(workspace,id));
      CREATE TABLE IF NOT EXISTS prism_managed_versions (
      workspace TEXT NOT NULL,version_id TEXT NOT NULL,source_id TEXT NOT NULL,PRIMARY KEY(workspace,version_id));
      CREATE TABLE IF NOT EXISTS prism_source_admission (
      resource TEXT PRIMARY KEY,workspace TEXT NOT NULL,source_id TEXT NOT NULL,job_id TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS prism_source_audit (
      id TEXT PRIMARY KEY,workspace TEXT NOT NULL,source_id TEXT NOT NULL,actor TEXT NOT NULL,
      event TEXT NOT NULL,job_id TEXT,created_at TEXT NOT NULL);'''


def local_migrate(conn):
    from . import assets
    ensure_schema(conn, 'managed_sources', LOCAL_SCHEMA + assets.SCHEMA)


@contextmanager
def connection(conn=None, readonly=False):
    if conn is not None:
        yield conn; return
    if enabled():
        from .cluster import db
        with db.connection() as handle: yield handle
    else:
        import sqlite3
        with storage.connect() as handle:
            handle.row_factory = sqlite3.Row
            local_migrate(handle)
            if not readonly: handle.execute('BEGIN IMMEDIATE')
            yield handle


def execute(conn, sql, args=()): return conn.execute(sql.replace('?', '%s') if enabled() else sql, args)


def pack(value):
    if enabled():
        from psycopg.types.json import Jsonb
        return Jsonb(value)
    return json.dumps(value, ensure_ascii=False)


def read(conn, identifier, required=True, lock=True):
    row = execute(conn, 'SELECT state FROM prism_managed_sources WHERE workspace=? AND id=?'+(' FOR UPDATE' if enabled() and lock else ''), (identity().workspace, identifier)).fetchone()
    if not row:
        if required: raise HTTPException(404, '관리형 SQL 데이터셋이 없습니다.')
        return None
    return row['state'] if isinstance(row['state'], dict) else json.loads(row['state'])


def write(conn, state):
    execute(conn, 'UPDATE prism_managed_sources SET state=? WHERE workspace=? AND id=?', (pack(state), identity().workspace, state['id']))


def audit(conn, state, event, job=None):
    execute(conn, 'INSERT INTO prism_source_audit VALUES (?,?,?,?,?,?,?)', (uuid4().hex, identity().workspace, state['id'], identity().subject, event, job, now()))


# Cache roles only within one synchronous response-building operation. The
# identity key prevents nested workspace/actor scopes from sharing decisions.
_CAPABILITY_ROLES = contextvars.ContextVar('managed_source_capability_roles', default=None)


@contextmanager
def capability_scope():
    from threading import get_ident
    current = _CAPABILITY_ROLES.get()
    if current is not None and current['active'] and current['thread'] == get_ident():
        yield
        return
    current = {'active': True, 'thread': get_ident(), 'roles': {}}
    token = _CAPABILITY_ROLES.set(current)
    try: yield
    finally:
        current['active'] = False
        current['roles'].clear()
        _CAPABILITY_ROLES.reset(token)


def refresh_member(conn=None):
    from . import accounts
    from threading import get_ident
    current = _CAPABILITY_ROLES.get()
    cache = current['roles'] if current is not None and current['active'] and current['thread'] == get_ident() else None
    key = (storage.catalog_path(), identity())
    if cache is not None and key in cache: return cache[key]
    # Authorization also runs inside source write transactions: avoid acquiring
    # another SQLite write lock to register a previously unseen account.
    if conn is not None and enabled():
        member = accounts.row(conn)
    else:
        with accounts.connection() as handle: member = accounts.row(handle)
    if member is None:
        member = {'role': 'member', 'status': 'active'}
    if member['status'] != 'active':
        raise HTTPException(403, '이 워크스페이스에서 이용이 중지된 계정입니다.')
    if member['role'] != 'admin' and accounts.bootstrap():
        member = {**dict(member), 'role': 'admin'}
    if cache is not None: cache[key] = member
    return member


def is_sql_delegate():
    try:
        subjects = json.loads(os.environ.get('PRISM_MANAGED_SOURCE_ADMINS', '[]'))
    except ValueError:
        return False
    return isinstance(subjects, list) and identity().subject in subjects


def refresh_allowed(state, conn=None):
    # Suspended accounts cannot refresh, including owners and delegates.
    member = refresh_member(conn)
    if identity().subject == state['owner'] or member['role'] == 'admin': return True
    return state.get('source_kind') != 'preparation' and is_sql_delegate()


def capabilities(state, *, authorized=False, conn=None):
    try:
        if not authorized: authorize(state)
        allowed = refresh_allowed(state, conn)
    except HTTPException:
        allowed = False
    return {'can_refresh': allowed, 'can_edit_schedule': allowed}


def authorize(state, manage=False, *, dataset_reader=None, refresh=False, conn=None):
    if refresh and not refresh_allowed(state, conn):
        raise HTTPException(403, '소유자 또는 관리자가 필요한 작업입니다.')
    if state.get('source_kind')=='preparation':
        from .features.datasets.renewable import authorize as authorize_preparation
        return authorize_preparation(state,manage,conn=conn, **({'dataset_reader': dataset_reader} if dataset_reader is not None else {}))
    from . import connectors
    entry = connectors.config().get(state['connection'])
    if not entry: raise HTTPException(403, '연결 권한이 변경되었습니다.')
    connectors.source(state['connection'], entry['kind'])
    if state.get('sql'):
        from .features.connections.query.execution import authorize as authorize_query
        from .features.connections.query.spec import QuerySpec
        authorize_query(QuerySpec.model_validate(state))
    elif state['table'] not in entry.get('tables', []): raise HTTPException(403, 'SQL 테이블 권한이 변경되었습니다.')
    if manage:
        from . import accounts
        if identity().subject != state['owner'] and not is_sql_delegate() and not accounts.bootstrap():
            raise HTTPException(403, '소유자 또는 관리자가 필요한 작업입니다.')
    return entry


def resource(entry):
    # Different aliases sharing credentials share a budget. resource_id groups
    # different read-only credentials of one physical source when configured.
    key = entry.get('resource_id')
    if not isinstance(key, str) or not key: raise HTTPException(422, 'SQL 소스 식별 설정이 필요합니다.')
    return hashlib.sha256(key.encode()).hexdigest()


from .features.connections.query.spec import Parameter
from .features.datasets.incremental import Incremental

class Create(BaseModel):
    expected_connection_revision: int | None = Field(default=None,ge=0)
    incremental: Incremental | None = None
    connection: str = Field(min_length=1, max_length=64)
    table: str = Field(default="", max_length=255)
    sql: str | None = Field(default=None,max_length=50000)
    parameters: dict[str,Parameter] = Field(default_factory=dict,max_length=64)
    timezone: str = "UTC"
    name: str = Field(min_length=1, max_length=120)
    timeout_seconds: int = Field(default=60, ge=1, le=3600)
    refresh_interval_seconds: int | None = Field(default=3600, ge=60, le=86400*30)

    @model_validator(mode='after')
    def query_or_table(self):
        if self.sql:
            if self.table: raise ValueError('Choose SQL or a table, not both.')
            from .features.connections.query.spec import QuerySpec
            QuerySpec.model_validate(self.model_dump())
        elif not self.table: raise ValueError('SQL or a registered table is required.')
        return self



class Schedule(BaseModel):
    refresh_interval_seconds: int | None = Field(default=None, ge=60, le=86400*30)


def summary(state, *, authorized=False, conn=None):
    return {**{key: state.get(key) for key in ('id','name','connection','table','timezone','owner','current_version_id','status','source_as_of','freshness','last_success_at','next_due_at','refresh_interval_seconds','last_error','created_at','schema_change','incremental','incremental_state','source_kind','preparation_source','last_input_versions')},'query_mode':bool(state.get('sql')),'file_refresh': state.get('source_kind') in {'sqlite','duckdb'} or 'last_file_revision' in state, **capabilities(state, authorized=authorized, conn=conn)}


@router.post('')
def create(spec: Create):
    from . import connectors
    entry = connectors.config().get(spec.connection)
    if not entry or entry.get('kind') not in connectors.SQL_KINDS | {'postgres','jdbc'}:
        raise HTTPException(422, '지원되는 SQL 연결을 선택해 주세요.')
    if entry['kind'] in {'sqlite','duckdb'} and 'refresh_interval_seconds' not in spec.model_fields_set:
        spec=spec.model_copy(update={'refresh_interval_seconds':None})
    state = {**spec.model_dump(exclude={'expected_connection_revision'}), 'source_kind':entry['kind'], 'id':uuid4().hex, 'owner':identity().subject, 'created_at':now(),
             'current_version_id':None, 'status':'idle', 'source_as_of':None, 'freshness':'unknown',
             'last_success_at':None, 'next_due_at':None, 'last_error':None, 'generation':0,
             'active_job':None, 'versions':[], 'history':[]}
    authorize(state, True); resource(entry)
    if state.get('incremental'):
        from .features.datasets.incremental import validate_columns
        validate_columns(state,entry)
    if spec.refresh_interval_seconds: state['next_due_at'] = now()
    with connection() as conn:
        if spec.expected_connection_revision is not None:
            # Serialize the final confirmation with connection replacement. Online
            # refreshes deliberately do not retain this one-time revision guard.
            current=execute(conn,'SELECT revision,enabled FROM prism_connections WHERE workspace=? AND alias=?'+(' FOR SHARE' if enabled() else ''),(identity().workspace,spec.connection)).fetchone()
            if not current or not current['enabled'] or current['revision']!=spec.expected_connection_revision:
                raise HTTPException(409,'Connection changed. Reload the connection and test SQL again.',headers={'X-Prism-Error-Code':'connection_revision_changed'})
        execute(conn, 'INSERT INTO prism_managed_sources VALUES (?,?,?)', (identity().workspace,state['id'],pack(state)))
        audit(conn,state,'created')
    return {**state, **capabilities(state, authorized=True)}


@router.post('/from-preparation')
def create_preparation(body:dict):
    from .features.datasets.renewable import Create,create
    from pydantic import ValidationError
    try:
        spec=Create.model_validate(body)
    except ValidationError as error:
        raise HTTPException(422, detail=error.errors(include_context=False)) from error
    return create(spec)


@router.get('')
@capability_scope()
def listing():
    with connection(readonly=True) as conn:
        rows = execute(conn, 'SELECT state FROM prism_managed_sources WHERE workspace=?', (identity().workspace,)).fetchall()
    result=[]
    for row in rows:
        state=row['state'] if isinstance(row['state'],dict) else json.loads(row['state'])
        try:
            from . import assets
            assets.visible('managed_source',state['id'])
            authorize(state)
        except HTTPException: continue
        result.append(summary(state, authorized=True))
    return result


@router.get('/{identifier}')
def detail(identifier: str):
    with connection(readonly=True) as conn: state=read(conn,identifier,lock=False)
    authorize(state)
    return {**state, **capabilities(state, authorized=True)}


@router.get('/{identifier}/schema-change')
def schema_change(identifier: str):
    from . import assets
    assets.visible('managed_source',identifier)
    state=detail(identifier)
    from .features.datasets.source_changes import impact
    with connection(readonly=True) as conn:
        versions=[row['version_id'] for row in execute(conn,
            'SELECT version_id FROM prism_managed_versions WHERE workspace=? AND source_id=?',
            (identity().workspace,identifier)).fetchall()]
    return {'source_id':identifier,'current_version_id':state['current_version_id'],
            'schema_change':state.get('schema_change'), 'impact':impact(identifier,versions),
            'policy':'strict','recovery':'Restore the source schema and retry, or register the changed query as a new dataset.'}


@router.patch('/{identifier}')
def schedule(identifier: str, spec: Schedule):
    with connection() as conn:
        state=read(conn,identifier);authorize(state,refresh=True,conn=conn)
        state['refresh_interval_seconds']=spec.refresh_interval_seconds
        state['next_due_at']=(datetime.now(timezone.utc)+timedelta(seconds=spec.refresh_interval_seconds)).isoformat() if spec.refresh_interval_seconds else None
        write(conn,state);audit(conn,state,'schedule_changed')
    return {**state, **capabilities(state, authorized=True)}


def reserve(conn, state, job_id):
    entry=authorize(state,refresh=True,conn=conn)
    if state['active_job']: raise HTTPException(409,'이 데이터셋의 갱신 작업이 이미 진행 중입니다.')
    key=resource(entry)
    existing=execute(conn,'SELECT job_id FROM prism_source_admission WHERE resource=?',(key,)).fetchone()
    if existing: raise HTTPException(409,'같은 SQL 소스의 갱신이 진행 중입니다.')
    execute(conn,'INSERT INTO prism_source_admission VALUES (?,?,?,?)',(key,identity().workspace,state['id'],job_id))
    state['generation']+=1;state['source_execution_uncertain']=False;state['active_job']=job_id;state['status']='queued';state['last_error']=None;state['schema_change']=None;state['incremental_error']=None
    state['history'] = ([{'id':job_id,'status':'queued','created_at':now(),'completed_at':None,'error':None,'version_id':None}]+state['history'])[:100]
    write(conn,state);audit(conn,state,'refresh_queued',job_id)
    payload={'job_id':job_id,'source_id':state['id'],'generation':state['generation'],'expected_version':state['current_version_id']}
    if state.get('source_kind')=='preparation':
        from .features.datasets.renewable import input_versions
        payload['input_versions']=input_versions(state)
        payload['_execution_pins']=payload['input_versions']
    return payload


class Refresh(BaseModel):
    full_reconcile: bool = False


@router.post('/{identifier}/refresh')
def refresh(identifier: str, spec: Refresh = Refresh()):
    return JSONResponse(submit_refresh(identifier,full_reconcile=spec.full_reconcile),status_code=202)


def submit_refresh(identifier, due_only=False, full_reconcile=False):
    from . import assets
    assets.visible('managed_source',identifier)
    with connection() as conn:
        if enabled(): conn.execute('SELECT pg_advisory_xact_lock(74213178)')
        state=read(conn,identifier);authorize(state,refresh=True,conn=conn)
        if due_only and (not state['next_due_at'] or state['next_due_at']>now()): return None
        job_id=uuid4().hex
        payload=reserve(conn,state,job_id)
        if full_reconcile:payload['full_reconcile']=True
        if enabled():
            from .cluster import repository
            result=repository.submit('managed_refresh',payload,conn=conn,identifier=job_id)
        else:
            # Reserve and durable queued-job creation commit before thread start.
            from . import jobs
            jobs.create_job(conn,job_id,'managed_refresh')
            result={'id':job_id,'kind':'managed_refresh','status':'queued','created_at':now(),'updated_at':now(),'result':None,'error':None}
    if not enabled():
        from . import jobs
        try: jobs.start_job(job_id,'managed_refresh',run_refresh,payload,pins=payload.get('input_versions'))
        except BaseException:
            with connection() as conn: finalize(conn,payload,job_id,error=ERROR)
            raise
    return result


def schema_signature(identifier):
    from . import polars_engine
    return [(name,str(dtype)) for name,dtype in polars_engine.source(identifier).collect_schema().items()]


def run_refresh(payload):
    from . import connectors
    job=attempt();job_id=job.job_id if job else payload.get('job_id')
    with connection() as conn:
        state=read(conn,payload['source_id']);authorize(state,refresh=True,conn=conn)
        if state['generation']!=payload['generation'] or state['current_version_id']!=payload['expected_version']:
            raise HTTPException(409,'오래된 갱신 작업은 게시할 수 없습니다.')
        if state['active_job']!=job_id: raise HTTPException(409,'갱신 작업 소유권이 변경되었습니다.')
        entry=authorize(state,refresh=True,conn=conn)
        if entry['kind'] in {'sqlite','duckdb'}:
            state['last_file_revision']=entry.get('_revision',0)
        state['status']='running';state['history'][0]['status']='running';write(conn,state);audit(conn,state,'refresh_started',job_id)
    entry=authorize(state,refresh=True)
    spec={key:state[key] for key in ('connection','table','name','timeout_seconds')}
    token=STRICT.set(True);source_token=REGISTER_SOURCE.set(state['id'])
    try:
        fn=connectors.import_postgres if entry['kind']=='postgres' else connectors.import_jdbc if entry['kind']=='jdbc' else connectors.import_relational
        if state.get('source_kind')=='preparation':
            from .features.datasets.renewable import run as run_preparation
            result=run_preparation(state,payload)
        elif state.get('incremental'):
            from .features.datasets.incremental import run as run_incremental
            result=run_incremental(state,full_reconcile=bool(payload.get('full_reconcile')))
        elif state.get('sql'):
            from .features.connections.query.execution import run as run_query
            spec.update({key:state[key] for key in ('sql','parameters','timezone')})
            result=run_query(spec)
        else: result=fn(spec)
        version=result['id']
        if version!=state.get('initial_snapshot_id'):
            with connection() as conn:
                execute(conn,'INSERT INTO prism_managed_versions VALUES (?,?,?) ON CONFLICT DO NOTHING',(identity().workspace,version,state['id']))
        signature=schema_signature(version)
        expected=state['versions'][0]['schema_signature'] if state['versions'] else None
        if expected is not None and signature != [tuple(v) for v in expected]:
            from .features.datasets.source_changes import schema_diff
            change={'detected_at':now(),'job_id':job_id,'base_version_id':payload['expected_version'],
                    'candidate_version_id':version,'policy':'strict',
                    'diff':schema_diff(expected,signature)}
            with connection() as conn:
                current=read(conn,state['id'])
                if current['generation']==payload['generation'] and current['active_job']==job_id:
                    current['schema_change']=change;write(conn,current)
                    audit(conn,current,'refresh_schema_changed',job_id)
            raise HTTPException(409,'SQL 스키마가 변경되어 새 버전 게시를 거부했습니다. 이전 성공 버전을 유지합니다.')
        return {'id':state['id'],'dataset_id':state['id'],'version_id':version,'schema_signature':signature,
                'rows':result['rows'],'columns':[{'name':c['name'],'dtype':c['dtype']} for c in result['columns']],
                'source_id':state['id'],'generation':payload['generation'],'expected_version':payload['expected_version'],'sql_execution':result.get('sql_execution'),
                **{key:result[key] for key in ('no_change','incremental_state','incremental_refresh','input_versions') if key in result}}
    except Exception as exc:
        from .features.datasets.incremental import SchemaChange, IncrementalError
        if isinstance(exc,IncrementalError):
            with connection() as conn:
                current=read(conn,state['id'])
                if current['generation']==payload['generation'] and current['active_job']==job_id:
                    current['incremental_error']=str(exc.detail)[:500];write(conn,current)
        if isinstance(exc,SchemaChange):
            from .features.datasets.source_changes import schema_diff
            expected=state['versions'][0]['schema_signature']
            with connection() as conn:
                current=read(conn,state['id'])
                if current['generation']==payload['generation'] and current['active_job']==job_id:
                    current['schema_change']={'detected_at':now(),'job_id':job_id,'base_version_id':payload['expected_version'],
                        'candidate_version_id':None,'policy':'strict','diff':schema_diff(expected,exc.signature)}
                    write(conn,current);audit(conn,current,'refresh_schema_changed',job_id)
        if source_failure_uncertain(exc):
            with connection() as conn:
                current=read(conn,state['id'])
                if current['generation']==payload['generation'] and current['active_job']==job_id:
                    current['source_execution_uncertain']=True;write(conn,current)
                    audit(conn,current,'refresh_remote_state_unknown',job_id)
        raise
    finally:
        REGISTER_SOURCE.reset(source_token);STRICT.reset(token)


def finalize(conn, payload, job_id, result=None, error=None):
    state=read(conn,payload['source_id'],False)
    if not state or state['active_job']!=job_id or state['generation']!=payload['generation']: return False
    if error is not None and state.get('source_execution_uncertain'):
        expire(conn,payload,job_id)
        return True
    if error is None and result is not None:
        if state['current_version_id']!=payload['expected_version']: raise HTTPException(409,'기준 버전이 변경되었습니다.')
        authorize(state,refresh=True,conn=conn)
        from . import assets
        if state['current_version_id'] and not result.get('no_change'):assets.snapshot(conn,'managed_source',state['id'],{'name':state['name'],'version_id':state['current_version_id'],'last_success_at':state['last_success_at'],'incremental_state':state.get('incremental_state')})
        state['current_version_id']=result['version_id'];state['last_success_at']=now()
        version={k:result[k] for k in ('version_id','rows','columns','schema_signature')};version['created_at']=now()
        if not result.get('no_change'):state['versions']=([version]+state['versions'])[:assets.policy(conn)['history_count']+1]
        if result.get('incremental_state'):state['incremental_state']=result['incremental_state']
        if result.get('input_versions'):state['last_input_versions']=result['input_versions']
        if result['version_id']!=state.get('initial_snapshot_id'):
            execute(conn,'INSERT INTO prism_managed_versions VALUES (?,?,?) ON CONFLICT DO NOTHING',(identity().workspace,result['version_id'],state['id']))
        state['status']='succeeded';state['last_error']=None;state['schema_change']=None
        event='refresh_published'
    else:
        state['status']='failed';state['last_error']=state.get('incremental_error') or ERROR;event='refresh_failed'
        if (state.get('schema_change') or {}).get('job_id')==job_id:
            state['last_error']='SQL 스키마가 변경되어 새 버전 게시를 거부했습니다. 스키마 차이를 확인하세요. 이전 성공 버전을 유지합니다.'
    state['active_job']=None
    interval=state['refresh_interval_seconds']
    state['next_due_at']=(datetime.now(timezone.utc)+timedelta(seconds=interval)).isoformat() if interval else None
    for item in state['history']:
        if item['id']==job_id:
            item.update(status=state['status'],completed_at=now(),error=state['last_error'],version_id=result['version_id'] if result and not error else None)
            if result and result.get('sql_execution'): item['sql_execution']=result['sql_execution']
            if result and result.get('incremental_refresh'):item['incremental_refresh']=result['incremental_refresh']
            if (state.get('schema_change') or {}).get('job_id')==job_id: item['schema_change']=state['schema_change']
            break
    write(conn,state);execute(conn,'DELETE FROM prism_source_admission WHERE job_id=?',(job_id,));audit(conn,state,event,job_id)
    return True


def resolve(identifier, *, dataset_reader=None):
    from . import assets
    assets.visible('managed_source',identifier)
    """Resolve/authorize logical IDs and authorize historical physical versions."""
    with connection(readonly=True) as conn:
        if enabled() and conn.execute("SELECT to_regclass('prism_managed_sources') AS name").fetchone()['name'] is None:
            return identifier,None
        state=read(conn,identifier,False,lock=False)
        if not state and execute(conn,'SELECT id FROM prism_managed_sources WHERE id=?',(identifier,)).fetchone():
            raise HTTPException(404,'데이터셋이 없습니다.')
        if state:
            authorize(state, **({'dataset_reader': dataset_reader} if dataset_reader is not None else {}))
            if not state['current_version_id']: raise HTTPException(409,'아직 성공한 SQL 스냅샷이 없습니다.')
            return state['current_version_id'],summary(state, authorized=True, conn=conn)
        row=execute(conn,'SELECT workspace,source_id FROM prism_managed_versions WHERE version_id=?',(identifier,)).fetchone()
        if row:
            if row['workspace']!=identity().workspace: raise HTTPException(404,'데이터셋이 없습니다.')
            assets.visible('managed_source',row['source_id'])
            authorize(read(conn,row['source_id'],lock=False), **({'dataset_reader': dataset_reader} if dataset_reader is not None else {}))
    return identifier,None


def scheduled_candidates(limit=100):
    """Reserve bounded eligible work, rotating sources and workspaces durably.

    The checkpoint is only scheduling fairness metadata, not an execution claim;
    submit_refresh still rechecks due time and source admission under its lock.
    """
    limit=max(1,min(1000,limit))
    if not enabled():
        # Legacy local catalogs may not have opened the connection registry yet.
        from .features.connections import repository as connections
        with connections.connection(): pass
    with connection() as conn:
        rows=execute(conn,"""WITH eligible AS (
            SELECT s.workspace,s.id,s.state,
                row_number() OVER (PARTITION BY s.workspace ORDER BY
                    COALESCE(s.state->>'scheduler_checked_at',''),s.id) AS rank
            FROM prism_managed_sources s
            LEFT JOIN prism_connections c ON c.workspace=s.workspace AND c.alias=s.state->>'connection'
            WHERE s.state->>'active_job' IS NULL
                AND NOT EXISTS (SELECT 1 FROM prism_asset_trash t
                    WHERE t.workspace=s.workspace AND t.kind='managed_source' AND t.asset_id=s.id)
                AND ((s.state->>'next_due_at' IS NOT NULL AND s.state->>'next_due_at'<=?) OR
                    (c.enabled=1 AND c.kind IN ('sqlite','duckdb')
                     AND (s.state->>'last_file_revision' IS NOT NULL OR s.state->>'current_version_id' IS NOT NULL)
                     AND c.revision>COALESCE(CAST(s.state->>'last_file_revision' AS INTEGER),0))))
            SELECT s.workspace,s.id,s.state FROM prism_managed_sources s
            JOIN eligible e ON e.workspace=s.workspace AND e.id=s.id
            ORDER BY e.rank,COALESCE(e.state->>'scheduler_checked_at',''),s.workspace,s.id
            LIMIT ?"""+(' FOR UPDATE OF s SKIP LOCKED' if enabled() else ''),(now(),limit)).fetchall()
        checked=now()
        for row in rows:
            state=row['state'] if isinstance(row['state'],dict) else json.loads(row['state'])
            state['scheduler_checked_at']=checked
            execute(conn,'UPDATE prism_managed_sources SET state=? WHERE workspace=? AND id=?',
                    (pack(state),row['workspace'],row['id']))
    return rows


def tick():
    for row in scheduled_candidates():
        try: schedule_candidate(row)
        except Exception:
            logging.getLogger(__name__).exception('Managed source scheduling failed: %s/%s',row['workspace'],row['id'])


def schedule_candidate(row):
    state=row['state'] if isinstance(row['state'],dict) else json.loads(row['state'])
    from . import assets,accounts
    with scope(state['owner'],row['workspace']),accounts.connection() as conn:
        if assets.hidden(conn,'managed_source',state['id']):return
    # File replacement is a durable refresh trigger, including uploads while
    # another version is running. Compare again after that attempt completes.
    if not state['active_job'] and ('last_file_revision' in state or state['current_version_id']):
        from . import connectors
        with scope(state['owner'],row['workspace']):
            entry=connectors.config().get(state['connection'])
            if entry and entry['kind'] in {'sqlite','duckdb'} and entry.get('_revision',0)>state.get('last_file_revision',0):
                with connection() as conn:
                    current=read(conn,state['id'])
                    if not current['active_job'] and entry['_revision']>current.get('last_file_revision',0):
                        current['next_due_at']=now();write(conn,current)
                    state=current
    if not state['next_due_at'] or state['next_due_at']>now() or state['active_job']: return
    with scope(state['owner'],row['workspace']):
        try: submit_refresh(state['id'],due_only=True)
        except HTTPException as exc:
            if exc.status_code==409: return
            with connection() as conn:
                current=read(conn,state['id'])
                current['status']='failed';current['last_error']=ERROR
                interval=current['refresh_interval_seconds']
                current['next_due_at']=(datetime.now(timezone.utc)+timedelta(seconds=interval)).isoformat() if interval else None
                write(conn,current);audit(conn,current,'scheduled_refresh_denied')



def recover_local():
    with connection() as conn:
        rows=execute(conn,'SELECT workspace,state FROM prism_managed_sources').fetchall()
        for row in rows:
            state=json.loads(row['state'])
            if state['active_job']:
                with scope(state['owner'],row['workspace']):
                    expire(conn,{'source_id':state['id'],'generation':state['generation']},state['active_job'])


def local_scheduler(stop, path):
    from . import workspaces
    log = logging.getLogger(__name__)
    next_retention=0.0
    next_enumeration_warning=0.0
    workspace_warnings={}
    while not stop.wait(1):
        current=monotonic()
        workspace_warnings={workspace: deadline for workspace, deadline in workspace_warnings.items() if deadline>current}
        due=current>=next_retention
        try: entries=workspaces.local_entries(path.parent)
        except Exception as exc:
            if current>=next_enumeration_warning:
                log.warning('Local managed source scheduler could not enumerate workspaces (%s)',type(exc).__name__)
                next_enumeration_warning=current+60
            continue
        for entry in entries:
            if stop.is_set(): break
            workspace=entry['id']
            try:
                with scope('local',workspace),storage.use_catalog(workspaces.local_catalog(workspace,path.parent)):
                    tick()
                    if due:
                        from . import activity,report_delivery
                        activity.tick();report_delivery.tick()
            except Exception as exc:
                if workspace not in workspace_warnings:
                    log.warning('Local managed source scheduler failed for workspace %s (%s)',workspace,type(exc).__name__)
                    workspace_warnings[workspace]=monotonic()+60
        if due: next_retention=monotonic()+60


def expire(conn,payload,job_id):
    """Lease loss cannot prove that remote SQL stopped: retain admission."""
    state=read(conn,payload['source_id'],False)
    if not state or state['active_job']!=job_id: return
    state['status']='failed';state['last_error']='원본 SQL 종료를 확인하지 못했습니다. 관리자가 원본 작업 종료 후 갱신을 다시 허용해야 합니다.'
    for item in state['history']:
        if item['id']==job_id: item.update(status='failed',completed_at=now(),error=state['last_error'])
    write(conn,state);audit(conn,state,'refresh_lease_lost',job_id)


class Release(BaseModel):
    confirmed_source_idle: bool = False


@router.post('/{identifier}/release-admission')
def release_admission(identifier: str, body: Release):
    if not body.confirmed_source_idle: raise HTTPException(422,'원본 SQL 작업이 종료되었는지 확인해야 합니다.')
    with connection() as conn:
        state=read(conn,identifier);authorize(state,True)
        job_id=state['active_job']
        if not job_id: raise HTTPException(409,'해제할 갱신 예약이 없습니다.')
        table='prism_jobs' if enabled() else 'jobs'
        row=execute(conn,'SELECT status FROM '+table+' WHERE id=?',(job_id,)).fetchone()
        if not row or row['status'] not in {'failed','cancelled'}: raise HTTPException(409,'실행 중인 작업의 예약은 해제할 수 없습니다.')
        state['source_execution_uncertain']=False;write(conn,state)
        finalize(conn,{'source_id':state['id'],'generation':state['generation']},job_id,error=ERROR)
        state=read(conn,identifier);state['generation']+=1;write(conn,state)
        audit(conn,state,'source_idle_confirmed',job_id)
    return summary(state, authorized=True)


def source_failure_uncertain(exc):
    """Only positively identified transport failures retain source admission.

    An arbitrary SQL/type/schema error does not imply a still-running query.
    Driver-specific cancellation beyond these signals is not guaranteed.
    """
    seen=set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc,(TimeoutError,ConnectionError)): return True
        if getattr(exc,'connection_invalidated',False): return True
        if type(exc).__module__.startswith('psycopg') and type(exc).__name__ in {'OperationalError','InterfaceError'} and not getattr(exc,'sqlstate',None): return True
        if any(kind in type(exc).__name__.upper() for kind in ('SQLTIMEOUT','SQLRECOVERABLE','SQLNONTRANSIENTCONNECTION','SQLTRANSIENTCONNECTION')): return True
        exc=exc.__cause__ or exc.__context__
    return False
