"""Durable jobs with outbox, leases, fencing, tenant quotas and optimistic boards."""
import hashlib
import json
import os
from contextlib import nullcontext
from time import monotonic
from uuid import uuid4,uuid5,NAMESPACE_URL
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from psycopg import Rollback
from . import db,cache,scheduling
from .context import identity,attempt
from ..infrastructure.tracing import RequestTrace, current_trace, event

INTERACTIVE={'chart','chart_previews','query'}
PRIVATE_TRANSPORT_KINDS=('agent_chat','agent_prompts')
KINDS={'analysis_candidates','feature_screening','connector_query','connector_query_preview','connection_test','distribution','report_delivery','agent_chat','agent_metadata','agent_insight','agent_prompts','upload','join','pivot','analysis','chart','chart_previews','query','export','demo','import','predict','connector_postgres','connector_s3','connector_sql','connector_object','connector_jdbc','connector_table','managed_refresh','prepare','prepare_preview'}


class LostLease(Exception): pass


def queue(kind): return 'prism.interactive' if kind in INTERACTIVE else 'prism.batch'


def fingerprint(kind,payload):
    logical=dict(payload)
    if 'input_object' in logical: logical['input_object']={'sha256':logical['input_object'].get('sha256') or logical['input_object']['etag'],'size':logical['input_object']['size']}
    return hashlib.sha256(json.dumps([kind,logical],sort_keys=True,separators=(',',':')).encode()).hexdigest()


def submit(kind,payload,key=None,conn=None,identifier=None):
    started = monotonic()

    def received(row, outcome):
        event('job.submit', started, outcome, job_id=row['id'], attempt=row['attempt'], kind=kind)
        return public(row)

    if kind not in KINDS: raise HTTPException(422,'지원하지 않는 작업입니다.')
    if key is not None and (not key or len(key)>200): raise HTTPException(422,'Idempotency-Key를 확인해 주세요.')
    from .. import storage
    from ..features.relationships.execution import prepare_payload
    payload=prepare_payload(kind,dict(payload))
    from ..features.metrics.service import prepare_payload as metric_payload
    payload=metric_payload(kind,payload)
    pins={**storage.capture_pins(payload),**payload.pop('_execution_pins',{}),**payload.pop('_metric_pins',{})}
    if pins: payload['_dataset_pins']=pins
    who=identity();digest=fingerprint(kind,payload)
    with (nullcontext(conn) if conn is not None else db.connection()) as conn:
        # Common read reuse does not allocate capacity. A nested transaction
        # releases any speculative job locks on a miss before taking admission
        # locks, preserving global -> workspace -> job lock ordering.
        # New idempotency aliases still use serialized admission below.
        if key is None and kind in INTERACTIVE:
            with conn.transaction():
                cached_key=cache.fingerprint(conn,kind,payload)
                reused=cache.reuse(conn,cached_key)
                if reused:
                    return received(reused, 'reused')
                raise Rollback()
        # Only actual admission (or a new idempotency binding) needs the shared
        # capacity lock. Limits remain atomic across workspaces.
        conn.execute('SELECT pg_advisory_xact_lock(74213178)')
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(who.workspace,))
        if key:
            alias=cache.request(conn,key)
            if alias:
                if alias['alias_hash']!=digest: raise HTTPException(409,'같은 Idempotency-Key에 다른 요청을 사용할 수 없습니다.')
                cache.protect(conn,alias['id'])
                return received(alias, 'reused')
            existing=conn.execute('SELECT * FROM prism_jobs WHERE workspace=%s AND idempotency_key=%s FOR UPDATE',(who.workspace,key)).fetchone()
            if existing:
                if existing['request_hash']!=digest: raise HTTPException(409,'같은 Idempotency-Key에 다른 요청을 사용할 수 없습니다.')
                cache.protect(conn,existing['id'])
                return received(existing, 'reused')
        query_key=cache.fingerprint(conn,kind,payload)
        reused=cache.reuse(conn,query_key)
        if reused:
            cache.remember_request(conn,key,digest,reused['id'])
            return received(reused, 'reused')
        count=conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE workspace=%s AND status IN ('queued','running')",(who.workspace,)).fetchone()['n']
        if count>=int(os.environ.get('PRISM_WORKSPACE_MAX_JOBS','20')): raise HTTPException(429,'워크스페이스의 동시 작업 한도를 초과했습니다.',headers={'Retry-After':'2'})
        total=conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status IN ('queued','running')").fetchone()['n']
        if total>=int(os.environ.get('PRISM_GLOBAL_MAX_JOBS','1000')): raise HTTPException(429,'전체 작업 대기열이 가득 찼습니다. 잠시 후 다시 시도해 주세요.',headers={'Retry-After':'5'})
        from ..features.jobs.resources import units, limit
        if units(kind)>scheduling.resource_capacity(kind):
            raise HTTPException(422,'This operation exceeds the configured workspace execution credits.')
        owned=conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE workspace=%s AND actor=%s AND status IN ('queued','running')",(who.workspace,who.subject)).fetchone()['n']
        if owned>=limit('PRISM_ACTOR_MAX_JOBS',10):
            raise HTTPException(429,'Your pending job limit is reached. Other workspace members retain their own allowance.',headers={'Retry-After':'2'})
        identifier=identifier or uuid4().hex
        # A v2 recommendation can be requested again explicitly. Replaying a
        # failed or lost worker attempt could spend a second provider request.
        max_attempts = 1 if kind == 'agent_prompts' and payload['spec'].get('contract_version') == 2 else int(os.environ.get('PRISM_MAX_ATTEMPTS','3'))
        trace=current_trace()
        row=conn.execute('INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,idempotency_key,max_attempts,request_id,request_route) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *',(identifier,who.workspace,who.subject,kind,Jsonb(payload),digest,key,max_attempts,trace.request_id,trace.route)).fetchone()
        conn.execute('INSERT INTO prism_outbox(job_id,queue) VALUES (%s,%s)',(identifier,queue(kind)))
        cache.register(conn,query_key,identifier)
        return received(row, 'queued')


def public(row):
    result=row['result']
    if result and 'export' in result: result={'download_url':f'/api/jobs/{row["id"]}/download','filename':result['export']['filename']}
    return {'id':row['id'],'kind':row['kind'],'status':row['status'],'attempt':row['attempt'],'created_at':row['created_at'].isoformat(),'updated_at':row['updated_at'].isoformat(),'result':result,'error':row['error']}


def get(identifier,raw=False,conn=None):
    with (nullcontext(conn) if conn is not None else db.connection()) as conn: row=conn.execute('SELECT * FROM prism_jobs WHERE workspace=%s AND id=%s',(identity().workspace,identifier)).fetchone()
    if not row or (row['kind'] in PRIVATE_TRANSPORT_KINDS and row['actor']!=identity().subject): raise HTTPException(404,'작업이 없습니다.')
    from .. import storage
    storage.authorize_payload(row['payload'])
    from ..features.agent_support.transport_authorization import authorize_transport
    authorize_transport(row['kind'],row['payload'],row['result'],identifier)
    return row if raw else public(row)


def list_jobs():
    from .. import storage
    from ..features.agent_support.transport_authorization import authorize_transport
    who = identity()
    # Ordinary results can contain megabytes of table cells or chart points.
    # The list only displays a dataset link, but private AI jobs still need
    # their reply for transport authorization.
    with db.connection() as conn:
        rows = conn.execute('''
            SELECT id,kind,status,attempt,created_at,updated_at,error,actor,payload,
                   CASE WHEN result ? 'dataset_id' THEN jsonb_build_object('dataset_id',result->'dataset_id') END AS result,
                   CASE WHEN actor=%s AND kind=ANY(%s) THEN result END AS private_result
            FROM prism_jobs WHERE workspace=%s ORDER BY created_at DESC LIMIT 20
        ''', (who.subject, list(PRIVATE_TRANSPORT_KINDS), who.workspace)).fetchall()
    visible=[]
    for row in rows:
        if row['kind'] in PRIVATE_TRANSPORT_KINDS and row['actor']!=who.subject:continue
        try:
            storage.authorize_payload(row['payload'])
            authorize_transport(row['kind'],row['payload'],row['private_result'],row['id'])
        except HTTPException: continue
        visible.append(public(row))
    return visible


def cancel(identifier,conn=None):
    """Cancellation wins atomically against finish; terminal results are immutable."""
    with (nullcontext(conn) if conn is not None else db.connection()) as conn:
        row=conn.execute('SELECT * FROM prism_jobs WHERE workspace=%s AND id=%s FOR UPDATE',(identity().workspace,identifier)).fetchone()
        if not row: raise HTTPException(404,'작업이 없습니다.')
        if row['status'] in {'queued','running'}:
            if row['actor']!=identity().subject: raise HTTPException(403,'작업을 시작한 사용자만 취소할 수 있습니다.')
            if cache.protected(conn,identifier): raise HTTPException(409,'다른 조회가 함께 사용 중인 작업입니다. 화면에서 대기를 중단할 수 있습니다.')
            if row['kind']=='managed_refresh':
                from .. import managed_sources
                if row['status']=='queued': managed_sources.finalize(conn,row['payload'],identifier,error=managed_sources.ERROR)
                else: managed_sources.expire(conn,row['payload'],identifier)
            scheduling.release(conn,identifier)
            cache.complete(conn,identifier,failed=True)
            row=conn.execute("UPDATE prism_jobs SET status='cancelled',lease_until=NULL,error=NULL,updated_at=now() WHERE id=%s RETURNING *",(identifier,)).fetchone()
            conn.execute('DELETE FROM prism_outbox WHERE job_id=%s AND delivered_at IS NULL',(identifier,))
            conn.execute('DELETE FROM prism_datasets WHERE workspace=%s AND origin_job=%s AND NOT published',(identity().workspace,identifier))
        return public(row)


def claim(identifier):
    lease=int(os.environ.get('PRISM_JOB_LEASE_SECONDS','90'))
    with db.connection() as conn:
        return scheduling.claim(conn,identifier,lease)


def heartbeat(identifier,fence):
    with db.connection() as conn:
        row=conn.execute("UPDATE prism_jobs SET lease_until=now()+(%s*interval '1 second'),updated_at=now() WHERE id=%s AND attempt=%s AND status='running' AND lease_until>now() RETURNING id",(int(os.environ.get('PRISM_JOB_LEASE_SECONDS','90')),identifier,fence)).fetchone()
        return row is not None


def guard(conn,check_account=True):
    from .. import accounts
    if check_account:accounts.assert_active(conn)
    current=attempt()
    if not current: raise LostLease('Dataset writes require a leased worker job')
    row=conn.execute("SELECT id FROM prism_jobs WHERE id=%s AND workspace=%s AND attempt=%s AND status='running' AND lease_until>now() FOR UPDATE",(current.job_id,identity().workspace,current.fence)).fetchone()
    if not row: raise LostLease('The worker no longer owns this job')


def finish(identifier,fence,result=None,error=None,retry=False):
    current=attempt()
    if not current or (current.job_id,current.fence)!=(identifier,fence): raise LostLease("Mismatched job attempt")
    if result is not None and len(json.dumps(result,allow_nan=False).encode())>8*1024*1024: raise HTTPException(413,'작업 결과가 너무 큽니다. 파일 내보내기를 사용해 주세요.')
    with db.connection() as conn:
        guard(conn,check_account=error is None)
        row=conn.execute('SELECT attempt,max_attempts,kind,payload FROM prism_jobs WHERE id=%s',(identifier,)).fetchone()
        if row['kind']=='managed_refresh':
            from .. import managed_sources
            # Full refresh retries are explicit: preserve source admission until
            # terminal publication/failure and never race an old SQL execution.
            retry=False
            if not managed_sources.finalize(conn,row['payload'],identifier,result=(result or {}).get('managed_refresh'),error=error):
                raise LostLease('Managed refresh generation no longer owns publication')
        if retry and row['attempt']<row['max_attempts']:
            conn.execute("UPDATE prism_jobs SET status='queued',lease_until=NULL,available_at=now()+(%s*interval '1 second'),error=NULL,updated_at=now() WHERE id=%s",(min(60,2**row['attempt']),identifier))
            conn.execute('INSERT INTO prism_outbox(job_id,queue,available_at) SELECT id,%s,available_at FROM prism_jobs WHERE id=%s',(queue(row['kind']),identifier))
            return 'retrying'
        else:
            if error is None:
                conn.execute('UPDATE prism_datasets SET published=TRUE WHERE workspace=%s AND origin_job=%s AND fence=%s AND profile IS NOT NULL',(identity().workspace,identifier,fence))
            conn.execute('UPDATE prism_jobs SET status=%s,result=%s,error=%s,lease_until=NULL,updated_at=now() WHERE id=%s',('failed' if error else 'succeeded',Jsonb(result) if result is not None else None,error,identifier))
            cache.complete(conn,identifier,result,failed=error is not None)
            from .. import activity
            activity.record("job",row["kind"],"failed" if error else "succeeded",conn=conn)
            return 'failed' if error else 'succeeded'


def recover_expired():
    started=monotonic()
    recovered=[]
    with db.connection() as conn:
        rows=conn.execute("SELECT id,kind,attempt,max_attempts,payload,workspace,actor,request_id,request_route FROM prism_jobs WHERE status='running' AND lease_until<now() FOR UPDATE SKIP LOCKED LIMIT 100").fetchall()
        for row in rows:
            failed=row['attempt']>=row['max_attempts'] or row['kind']=='managed_refresh'
            conn.execute("UPDATE prism_jobs SET status=%s,error=%s,lease_until=NULL,available_at=now(),updated_at=now() WHERE id=%s",('failed' if failed else 'queued','워커 재시도 한도를 초과했습니다.' if failed else None,row['id']))
            if row['kind']=='managed_refresh':
                from .. import managed_sources
                from .context import scope
                with scope(row['actor'],row['workspace']): managed_sources.expire(conn,row['payload'],row['id'])
            if not failed: conn.execute('INSERT INTO prism_outbox(job_id,queue) VALUES (%s,%s)',(row['id'],queue(row['kind'])))
            recovered.append((row,'failed' if failed else 'retrying'))
        # Confirmed broker delivery can still be lost before claim (for example a DB
        # outage inside a consumer). Re-publish old queued jobs; claim is idempotent.
        waiting=conn.execute("SELECT j.id,j.kind FROM prism_jobs j WHERE j.status='queued' AND j.available_at<=now() AND j.updated_at<now()-interval '60 seconds' AND NOT EXISTS (SELECT 1 FROM prism_outbox o WHERE o.job_id=j.id AND o.delivered_at IS NULL) FOR UPDATE OF j SKIP LOCKED LIMIT 100").fetchall()
        for job in waiting:
            conn.execute('UPDATE prism_jobs SET updated_at=now() WHERE id=%s',(job['id'],))
            conn.execute('INSERT INTO prism_outbox(job_id,queue) VALUES (%s,%s)',(job['id'],queue(job['kind'])))
    for row,outcome in recovered:
        event('job.lease_expired',started,outcome,job_id=row['id'],attempt=row['attempt'],kind=row['kind'],
              trace=RequestTrace(row['request_id'],row['request_route']))
    return len(rows)+len(waiting)


def dataset_row(identifier, *, dataset_reader=None, projection='full'):
    from .. import storage,assets
    assets.visible('dataset',identifier)
    identifier=storage.resolve_identifier(identifier, **({'dataset_reader': dataset_reader} if dataset_reader is not None else {}))
    current=attempt()
    fields = {
        'full': '*',
        'definition': 'definition',
        'dimensions': "definition,jsonb_build_object('rows',profile->'rows','columns',profile->'columns') AS profile",
        'chart': "definition,jsonb_build_object('rows',profile->'rows','columns',profile->'columns',"
                 "'summary',COALESCE(profile->'summary','[]'::jsonb)) AS profile",
    }[projection]
    with db.connection() as conn:
        row=conn.execute(f'SELECT {fields} FROM prism_datasets WHERE workspace=%s AND id=%s AND (published OR (origin_job=%s AND fence=%s))',(identity().workspace,identifier,current.job_id if current else '',current.fence if current else -1)).fetchone()
    if not row: raise HTTPException(404,'데이터셋이 없습니다.')
    return row


def dataset_pending(identifier,name,definition):
    with db.connection() as conn:
        guard(conn);job=attempt();who=identity()
        existing=conn.execute('SELECT origin_job FROM prism_datasets WHERE workspace=%s AND id=%s',(who.workspace,identifier)).fetchone()
        if existing and existing['origin_job']!=job.job_id: raise HTTPException(409,'데이터셋 ID 충돌입니다.')
        conn.execute('INSERT INTO prism_datasets(workspace,id,name,definition,actor,origin_job,fence) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(workspace,id) DO UPDATE SET name=excluded.name,definition=excluded.definition,profile=NULL,published=FALSE,fence=excluded.fence',(who.workspace,identifier,name,Jsonb(definition),who.subject,job.job_id,job.fence))


def dataset_profile(identifier,profile):
    with db.connection() as conn:
        guard(conn)
        conn.execute('UPDATE prism_datasets SET profile=%s WHERE workspace=%s AND id=%s AND origin_job=%s AND fence=%s',(Jsonb(profile),identity().workspace,identifier,attempt().job_id,attempt().fence))


def upgrade_dataset_statistics(identifier, profile):
    """Enrich an authorized immutable version without changing publication/lineage."""
    previous = dataset_row(identifier)
    with db.connection() as conn:
        if attempt() is not None: guard(conn)
        conn.execute('UPDATE prism_datasets SET profile=%s WHERE workspace=%s AND id=%s AND profile IS NOT DISTINCT FROM %s',
                     (Jsonb(profile), identity().workspace, identifier, Jsonb(previous['profile']) if previous['profile'] is not None else None))


def dataset_discard(identifier):
    with db.connection() as conn:
        guard(conn)
        conn.execute('DELETE FROM prism_datasets WHERE workspace=%s AND id=%s AND origin_job=%s AND fence=%s AND NOT published',(identity().workspace,identifier,attempt().job_id,attempt().fence))


def datasets(*, include_catalog_definition=False):
    # Catalog polling needs dimensions, not previews and every column statistic.
    # Project in PostgreSQL to keep large profiles off the API connection.
    definition = ',definition' if include_catalog_definition else ''
    with db.connection() as conn:
        rows=conn.execute("SELECT id,name,created_at,definition->>'kind' AS kind,"
                          "(profile->>'rows')::bigint AS row_count,"
                          "jsonb_array_length(profile->'columns') AS column_count"+definition+
                          ' FROM prism_datasets WHERE workspace=%s AND published ORDER BY created_at DESC',
                          (identity().workspace,)).fetchall()
    return [{'id':row['id'],'name':row['name'],'created_at':row['created_at'].isoformat(),
             'kind':row['kind'],'rows':row['row_count'],'column_count':row['column_count'],
             **({'_catalog_definition':row['definition']} if include_catalog_definition else {})} for row in rows]


def dashboards():
    from . import sharing
    with db.connection() as conn: rows=conn.execute('SELECT id,name,widgets,revision FROM prism_dashboards WHERE workspace=%s ORDER BY updated_at',(identity().workspace,)).fetchall()
    return sharing.filter_boards(rows)


def save_dashboard(identifier,name,widgets,revision=None):
    from . import sharing
    from .. import assets
    with db.connection() as conn:
        assets.lock(conn)
        from ..agent import validate_saved_references
        validate_saved_references(conn,widgets)
        if assets.hidden(conn,'dashboard',identifier):raise HTTPException(410,'휴지통에 있는 대시보드입니다.')
        for widget in widgets:
            if widget.get('kind', 'chart') in {'chart', 'analysis', 'table', 'agent'}: dataset_row(widget['datasetId'])
        if revision is not None:
            previous=sharing.require(conn,identifier,'edit',lock=True)
            if previous['revision']!=revision:raise HTTPException(409,'대시보드가 변경되었습니다. 새로고침하세요.')
            assets.snapshot(conn,'dashboard',identifier,previous)
        if revision is None:
            row=conn.execute('INSERT INTO prism_dashboards(workspace,id,name,widgets,actor) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id,name,widgets,revision',(identity().workspace,identifier,name,Jsonb(widgets),identity().subject)).fetchone()
        else:
            row=conn.execute('UPDATE prism_dashboards SET name=%s,widgets=%s,revision=revision+1,actor=%s,updated_at=now() WHERE workspace=%s AND id=%s AND revision=%s RETURNING id,name,widgets,revision',(name,Jsonb(widgets),identity().subject,identity().workspace,identifier,revision)).fetchone()
        if not row: raise HTTPException(409,'다른 사용자가 대시보드를 변경했습니다. 서버 버전을 확인해 주세요.')
        if revision is None: sharing.created(conn,identifier)
        return sharing.decorate(conn,row)


def default_dashboard():
    identifier=uuid5(NAMESPACE_URL,'prism-default:'+identity().workspace).hex
    with db.connection() as conn:
        conn.execute('INSERT INTO prism_dashboards(workspace,id,name,widgets,actor) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',(identity().workspace,identifier,'나의 첫 번째 대시보드',Jsonb([]),identity().subject))
    return dashboards()
