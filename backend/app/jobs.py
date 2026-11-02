"""Bounded local background queue with persistent job states."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import HTTPException
from . import storage

EXECUTOR=ThreadPoolExecutor(max_workers=2,thread_name_prefix='prism-job')
PENDING=threading.BoundedSemaphore(8)


def now(): return datetime.now(timezone.utc).isoformat()


def submit(kind, function, *args):
    if not PENDING.acquire(blocking=False): raise HTTPException(503,'가져오기 작업 대기열이 가득 찼습니다.')
    identifier=uuid4().hex
    path=storage.catalog_path()
    try:
        with storage.connect() as connection: connection.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',(identifier,kind,'queued',now(),now(),None,None))
    except BaseException:
        PENDING.release();raise
    from .cluster.context import identity, scope
    who = identity()
    def work():
        with storage.use_catalog(path), scope(who.subject, who.workspace):
            try:
                with storage.connect() as connection: connection.execute('UPDATE jobs SET status=?,updated_at=? WHERE id=?',('running',now(),identifier))
                result=function(*args)
                with storage.connect() as connection: connection.execute('UPDATE jobs SET status=?,updated_at=?,result=? WHERE id=?',('succeeded',now(),json.dumps({'analysis':result} if kind=='analysis' else {'value':result} if kind.startswith('agent_') else {'dataset_id':result['id']},allow_nan=False),identifier))
            except BaseException as exc:
                message=exc.detail if isinstance(exc,HTTPException) else '작업을 완료하지 못했습니다. 파일 형식과 서버 자원을 확인해 주세요.'
                with storage.connect() as connection: connection.execute('UPDATE jobs SET status=?,updated_at=?,error=? WHERE id=?',('failed',now(),str(message),identifier))
            finally: PENDING.release()
    EXECUTOR.submit(work)
    return get(identifier)


def get(identifier):
    from .cluster.context import enabled
    if enabled():
        from .cluster.repository import get
        return get(identifier)
    with storage.connect() as connection: row=connection.execute('SELECT id,kind,status,created_at,updated_at,result,error FROM jobs WHERE id=?',(identifier,)).fetchone()
    if not row: raise HTTPException(404,'작업이 없습니다.')
    result=dict(zip(['id','kind','status','created_at','updated_at','result','error'],row))
    result['result']=json.loads(result['result']) if result['result'] else None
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
        connection.execute("UPDATE jobs SET status='failed',updated_at=?,error=? WHERE status IN ('queued','running')",(now(),'서버가 재시작되어 작업이 중단되었습니다. 다시 실행해 주세요.'))
