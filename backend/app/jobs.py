"""Bounded local queue with durable states and atomic managed-source publication."""
import time
import json
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import HTTPException
from . import storage
from .features.jobs.resources import LIGHT, admission
from .infrastructure.tracing import current_trace, event, trace_scope

logger=logging.getLogger(__name__)


def _env_int(name,default,low,high):
    """Read a bounded integer setting, falling back to the default when invalid."""
    raw=os.environ.get(name)
    if raw is None or not raw.strip(): return default
    try: value=int(raw)
    except ValueError: value=None
    if value is None or not low<=value<=high:
        logger.warning('Ignoring invalid %s=%r; using %d (allowed %d-%d)',name,raw,default,low,high)
        return default
    return value


JOB_WORKERS=_env_int('PRISM_JOB_WORKERS',2,1,64)
JOB_PENDING=_env_int('PRISM_JOB_PENDING',8,1,1024)
EXECUTOR=ThreadPoolExecutor(max_workers=JOB_WORKERS,thread_name_prefix='prism-job')
PENDING=threading.BoundedSemaphore(JOB_PENDING)
PREVIEW_EXECUTOR=ThreadPoolExecutor(max_workers=1,thread_name_prefix='prism-preview')
PREVIEW_PENDING=threading.BoundedSemaphore(4)
_LOCAL_WORK={}
_LOCAL_WORK_LOCK=threading.Lock()
INTERRUPTED_ERROR='서버가 재시작되어 작업이 중단되었습니다. 다시 실행해 주세요.'

def pending(kind): return PREVIEW_PENDING if kind in LIGHT else PENDING


def now(): return datetime.now(timezone.utc).isoformat()


def create_job(conn,identifier,kind):
    conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',(identifier,kind,'queued',now(),now(),None,None))


def dataset_references(kind,args):
    refs={}
    if kind in {'analysis_candidates','feature_screening','analysis','pivot','prepare','prepare_preview','distribution'} and args and isinstance(args[0],str): refs['identifier']=args[0]
    if kind in {'prepare','prepare_preview'} and len(args)>1:
        refs['sources']=[{'dataset_id':n['dataset_id']} for n in args[1].get('graph',[]) if n.get('mode')=='source' and n.get('dataset_id')]
    if kind.startswith('agent_') and len(args)>1 and isinstance(args[1],dict): refs=args[1]
    if kind=='upload' and len(args)>1 and args[1] is not None: refs['input_file']=str(args[1])
    if kind=='join' and args: refs['spec']=args[0].model_dump()
    if kind=='predict' and len(args)>1: refs.update(identifier=args[1],model_id=args[0])
    return refs


def submit(kind,function,*args):
    if not pending(kind).acquire(blocking=False):
        # Explicitly rejected before job creation: clients may retry this admission.
        raise HTTPException(503,'가져오기 작업 대기열이 가득 찼습니다.',headers={'Retry-After':'2','X-Prism-Error-Code':'queue_capacity'})
    identifier=uuid4().hex
    release=None
    try:
        from .cluster.context import identity
        who=identity()
        release=admission.reserve(kind,(who.workspace,who.subject))
        pins=storage.capture_pins(dataset_references(kind,args))
        with storage.connect() as conn: create_job(conn,identifier,kind)
        start_job(identifier,kind,function,*args,slots_reserved=True,pins=pins,admission_release=release)
    except BaseException:
        if release: release()
        pending(kind).release();raise
    return get(identifier)


def start_job(identifier,kind,function,*args,slots_reserved=False,pins=None,admission_release=None):
    if not slots_reserved and not pending(kind).acquire(blocking=False):
        with storage.connect() as conn: conn.execute("UPDATE jobs SET status='failed',error=?,updated_at=? WHERE id=?",('가져오기 작업 대기열이 가득 찼습니다.',now(),identifier))
        raise HTTPException(503,'가져오기 작업 대기열이 가득 찼습니다.')
    try:
        _dispatch(identifier,kind,function,args,pins,admission_release)
    except BaseException as exc:
        if not slots_reserved: pending(kind).release()
        # A persisted job that was never handed to a worker is terminal, not queued.
        try:
            with storage.connect() as conn:
                conn.execute("UPDATE jobs SET status='failed',updated_at=?,error=? WHERE id=? AND status='queued'",
                             (now(),'작업 실행기를 시작하지 못했습니다. 다시 실행해 주세요.',identifier))
        except Exception:
            import logging
            logging.getLogger(__name__).warning('Could not persist local admission failure')
        if isinstance(exc,HTTPException) and exc.headers and exc.headers.get('X-Prism-Error-Code')=='queue_capacity':
            raise HTTPException(exc.status_code,exc.detail) from exc
        raise


def _dispatch(identifier,kind,function,args,pins,admission_release=None):
    from .cluster.context import identity
    who=identity()
    release=admission_release or admission.reserve(kind,(who.workspace,who.subject))
    try:
        _dispatch_reserved(identifier,kind,function,args,pins,release)
    except BaseException:
        release()
        raise

def _dispatch_reserved(identifier,kind,function,args,pins,release):
    trace = current_trace()
    path=storage.catalog_path()
    # Persist scope for post-completion reads, not only the worker context.
    refs={**dataset_references(kind,args),'_dataset_pins':pins or {}}
    with storage.connect() as conn:
        conn.execute('INSERT OR IGNORE INTO job_dataset_pins VALUES (?,?)',(identifier,json.dumps(refs)))
    from .cluster.context import identity, scope
    who=identity()
    if kind=='managed_refresh': args[0]['job_id']=identifier
    admitted_at=time.monotonic()
    key=(str(path),identifier);cleanup_lock=threading.Lock();cleaned=False
    def cleanup():
        nonlocal cleaned
        with cleanup_lock:
            if cleaned:return
            cleaned=True
        with _LOCAL_WORK_LOCK:_LOCAL_WORK.pop(key,None)
        release();pending(kind).release()
    def work():
        started=time.monotonic()
        outcome='error'
        with trace_scope(trace),storage.use_catalog(path),scope(who.subject,who.workspace),storage.pin_scope(pins):
            try:
                with storage.connect() as conn:
                    changed = conn.execute("UPDATE jobs SET status=?,updated_at=? WHERE id=? AND status='queued'",('running',now(),identifier)).rowcount
                if not changed: return
                started=time.monotonic()
                from .features.agent_progress import job_scope
                with job_scope(identifier):
                    result=function(*args)
                timing={'worker_queue_ms':round((started-admitted_at)*1000,3),'worker_execute_ms':round((time.monotonic()-started)*1000,3)}
                if kind=='managed_refresh':
                    from . import managed_sources
                    with managed_sources.connection() as conn:
                        if not managed_sources.finalize(conn,args[0],identifier,result=result): raise HTTPException(409,'오래된 작업 게시를 거부했습니다.')
                        conn.execute('UPDATE jobs SET status=?,updated_at=?,result=? WHERE id=?',('succeeded',now(),json.dumps({'dataset_id':result['id'],'version_id':result['version_id']}),identifier))
                else:
                    payload={'analysis':result} if kind=='analysis' else {'value':result} if kind.startswith('agent_') or kind in {'analysis_candidates','feature_screening','prepare_preview','report_delivery','distribution','connection_test','connector_query_preview'} else {'dataset_id':result['id']}
                    payload['measurements']=timing
                    with storage.connect() as conn: conn.execute("UPDATE jobs SET status=?,updated_at=?,result=? WHERE id=? AND status='running'",('succeeded',now(),json.dumps(payload,allow_nan=False),identifier))
            except BaseException as exc:
                message=str(exc.detail)[:500] if isinstance(exc,HTTPException) else '작업을 완료하지 못했습니다. 파일 형식과 서버 자원을 확인해 주세요.'
                if kind=='managed_refresh':
                    from . import managed_sources
                    message=managed_sources.ERROR
                    with managed_sources.connection() as conn:
                        managed_sources.finalize(conn,args[0],identifier,error=message)
                        conn.execute("UPDATE jobs SET status=?,updated_at=?,error=? WHERE id=? AND status='running'",('failed',now(),message,identifier))
                else:
                    with storage.connect() as conn: conn.execute("UPDATE jobs SET status=?,updated_at=?,error=? WHERE id=? AND status='running'",('failed',now(),message,identifier))
            finally:
                from . import activity
                try:
                    outcome=get(identifier)['status']
                    activity.safe_record('job',kind,outcome)
                finally:
                    try:
                        event('job.attempt',started,outcome,job_id=identifier,attempt=1,kind=kind)
                    finally:
                        cleanup()
    with _LOCAL_WORK_LOCK:_LOCAL_WORK[key]={'cleanup':cleanup,'future':None}
    try:
        future=(PREVIEW_EXECUTOR if kind in LIGHT else EXECUTOR).submit(work)
        with _LOCAL_WORK_LOCK:
            if key in _LOCAL_WORK:_LOCAL_WORK[key]['future']=future
    except BaseException:
        with _LOCAL_WORK_LOCK:_LOCAL_WORK.pop(key,None)
        raise
    event('job.submit',admitted_at,'queued',job_id=identifier,attempt=0,kind=kind)


def get(identifier):
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import get
        return get(identifier)
    with storage.connect() as connection:
        row=connection.execute('SELECT id,kind,status,created_at,updated_at,result,error FROM jobs WHERE id=?',(identifier,)).fetchone()
        refs=connection.execute('SELECT pins FROM job_dataset_pins WHERE job_id=?',(identifier,)).fetchone()
    if refs: storage.authorize_payload(json.loads(refs[0]))
    if not row: raise HTTPException(404,'작업이 없습니다.')
    result=dict(zip(['id','kind','status','created_at','updated_at','result','error'],row))
    result['result']=json.loads(result['result']) if result['result'] else None
    from .features.agent_support.transport_authorization import authorize_transport
    authorize_transport(result['kind'],json.loads(refs[0]) if refs else {},result['result'],identifier)
    return result


def list_jobs():
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import list_jobs
        return list_jobs()
    with storage.connect() as connection:
        records=connection.execute('SELECT id,kind,status,created_at,updated_at,result,error FROM jobs ORDER BY created_at DESC LIMIT 20').fetchall()
    result=[]
    for row in records:
        try: get(row[0])
        except HTTPException: continue
        item=dict(zip(['id','kind','status','created_at','updated_at','result','error'],row))
        payload=json.loads(item['result']) if item['result'] else None
        item['result']={'dataset_id':payload['dataset_id']} if payload and 'dataset_id' in payload else None
        result.append(item)
    return result


def recover_interrupted():
    from .cluster.context import enabled
    if enabled(): return
    # This local queue is designed for one API process. It does not pretend to
    # resume a native query after its process has exited.
    with storage.connect() as connection:
        for path in _active_inputs(connection):
            try: path.unlink(missing_ok=True)
            except OSError: logger.warning('Could not remove input of interrupted job: %s',path)
        connection.execute("UPDATE jobs SET status='failed',updated_at=?,error=? WHERE status IN ('queued','running')",(now(),INTERRUPTED_ERROR))


def _active_inputs(connection):
    """Spooled input files referenced by queued or running jobs in this catalog."""
    rows=connection.execute("SELECT p.pins FROM job_dataset_pins p JOIN jobs j ON j.id=p.job_id WHERE j.status IN ('queued','running')").fetchall()
    paths=[]
    for row in rows:
        try: value=json.loads(row[0]).get('input_file')
        except (ValueError,AttributeError): continue
        if value: paths.append(Path(value))
    return paths


def sweep_stale_uploads(max_age_hours=None):
    """Delete aged spooled uploads and orphaned ``*.partial`` files; return the number removed."""
    if max_age_hours is None: max_age_hours=_env_int('PRISM_UPLOAD_SWEEP_HOURS',24,1,24*365)
    root=storage.catalog_path().parent
    cutoff=time.time()-max_age_hours*3600
    with storage.connect() as connection: protected={p.resolve() for p in _active_inputs(connection)}
    removed=0
    for folder,pattern in ((root/'uploads','*'),(root/'files','*.partial')):
        if not folder.is_dir(): continue
        for path in folder.glob(pattern):
            try:
                if not path.is_file() or path.resolve() in protected or path.stat().st_mtime>=cutoff: continue
                path.unlink();removed+=1
            except OSError: logger.warning('Could not sweep stale file: %s',path)
    if removed: logger.info('Swept %d stale upload/partial file(s)',removed)
    return removed


def release_cancelled_future(identifier):
    """Release reservations for a job cancelled while it was still queued."""
    with _LOCAL_WORK_LOCK:entry=_LOCAL_WORK.get((str(storage.catalog_path()),identifier))
    if entry:
        if entry['future'] is not None:entry['future'].cancel()
        entry['cleanup']()


def cancel_agent(identifier):
    """Cancel queued native queries or stop local agent work at a cooperative boundary."""
    job = get(identifier)  # Recheck access in the caller's workspace.
    if job['kind'] in {'distribution','feature_screening'}:
        with storage.connect() as conn:
            changed=conn.execute("UPDATE jobs SET status='cancelled',updated_at=?,error=NULL WHERE id=? AND status='queued'",(now(),identifier)).rowcount
        if not changed:
            current=get(identifier)
            if current['status']=='running':
                operation = 'distribution' if job['kind'] == 'distribution' else 'feature screening'
                raise HTTPException(409, f'Running native {operation} queries cannot be interrupted; queued work can be cancelled.')
            return current
        release_cancelled_future(identifier)
        return get(identifier)
    if not job['kind'].startswith('agent_'):
        raise HTTPException(409, 'Local cancellation is supported for AI agent, queued distribution and queued feature screening jobs only.')
    with storage.connect() as conn:
        conn.execute("UPDATE jobs SET status='cancelled',updated_at=?,error=NULL WHERE id=? AND status IN ('queued','running')", (now(), identifier))
    return get(identifier)
