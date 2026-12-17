"""RabbitMQ quorum queues. PostgreSQL, rather than Celery's result backend, owns state."""
import os
from celery import Celery
from kombu import Queue,Exchange
from ..infrastructure.tracing import RequestTrace, event, trace_scope

if os.environ.get('DATA_VIZ_MODE')=='cluster' and not os.environ.get('PRISM_BROKER_URL'): raise RuntimeError('PRISM_BROKER_URL is required in cluster mode')

def recycling_limits():
    # Restarting both lanes every 20 jobs caused a cold import stall in bursts.
    # The launcher supplies a cgroup-aware RSS cap. Keep one for direct Celery too.
    count = int(os.getenv('PRISM_WORKER_MAX_TASKS_PER_CHILD', '100'))
    memory = int(os.getenv('PRISM_WORKER_PROCESS_MEMORY_MIB', '3072'))
    if not 1 <= count <= 10000 or memory < 1:
        raise ValueError('Invalid worker recycling limits')
    return {'worker_max_tasks_per_child': count, 'worker_max_memory_per_child': memory * 1024}


app=Celery('prism',broker=os.environ.get('PRISM_BROKER_URL','amqp://guest:guest@localhost:5672//'))
app.conf.update(task_serializer='json',accept_content=['json'],result_serializer='json',task_ignore_result=True,
    task_acks_late=True,task_reject_on_worker_lost=True,worker_prefetch_multiplier=1,
    worker_cancel_long_running_tasks_on_connection_loss=True,broker_connection_retry_on_startup=True,
    broker_connection_timeout=5,broker_transport_options={'confirm_publish':True,'connect_timeout':5,'read_timeout':10,'write_timeout':10},task_publish_retry=False,
    task_queues=tuple(Queue(name,exchange=Exchange(name,type='direct',durable=True),routing_key=name,durable=True,queue_arguments={'x-queue-type':'quorum'}) for name in ('prism.interactive','prism.batch')),
    task_default_queue='prism.batch',worker_detect_quorum_queues=True,
    # Per-task limits prevent Billiard's pool default from overriding AI's disabled limit.
    task_time_limit=None, **recycling_limits())


@app.task(name='prism.execute',acks_late=True,reject_on_worker_lost=True,time_limit=int(os.environ.get('PRISM_TASK_TIME_LIMIT','3600')))
def execute(identifier):
    return _execute(identifier, execute.request)


@app.task(name='prism.execute_ai',acks_late=True,reject_on_worker_lost=True,time_limit=0,soft_time_limit=0)
def execute_ai(identifier):
    return _execute(identifier, execute_ai.request)


def _execute(identifier, request):
    import logging
    import threading
    import time
    from uuid import uuid5,NAMESPACE_URL
    from fastapi import HTTPException
    from . import repository,operations,blobs
    from .. import storage
    from pathlib import Path
    import shutil
    from .context import scope,Attempt
    row=repository.claim(identifier)
    if not row: return
    trace=RequestTrace(row.get('request_id'),row.get('request_route'))
    started=time.monotonic()
    outcome='error'
    stop=threading.Event()
    managed_child=not request.called_directly and not request.is_eager
    def renew():
        lease=int(os.environ.get('PRISM_JOB_LEASE_SECONDS','90'))
        interval=max(1,min(5,lease//3))
        confirmed=time.monotonic()
        while not stop.wait(interval):
            lost=False
            try:
                lost=not repository.heartbeat(identifier,row['attempt'])
                if not lost: confirmed=time.monotonic()
            except Exception:
                logging.getLogger(__name__).warning('Job heartbeat unavailable')
                lost=time.monotonic()-confirmed>=lease
            if lost:
                logging.getLogger(__name__).warning('Stopping execution after cancellation or lease loss: %s',identifier)
                # This is the Celery prefork task child, never its supervisor or an
                # eager/direct caller. Exiting also interrupts native computation.
                # A redelivered message cannot claim a cancelled job; fencing
                # prevents a stale attempt from publishing anything meanwhile.
                if managed_child:
                    event('job.attempt',started,'lease_lost',job_id=identifier,attempt=row['attempt'],kind=row['kind'],trace=trace)
                    os._exit(0)
                return
    thread=threading.Thread(target=renew,daemon=True);thread.start()
    with trace_scope(trace),scope(row['actor'],row['workspace'],Attempt(identifier,row['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+identifier).hex)):
        working=Path(os.environ['DATA_VIZ_DATA_DIR'])/'work'/identifier/str(row['attempt'])
        try:
            started=time.monotonic()
            from datetime import datetime,timezone
            elapsed_since_submission=max(0,(datetime.now(timezone.utc)-row['created_at']).total_seconds()*1000) if row.get('created_at') else None
            with storage.use_catalog(working/'workspace.sqlite3'),blobs.cache_scope(): result=operations.execute(row['kind'],row['payload'])
            result['measurements']={'submission_to_attempt_ms':round(elapsed_since_submission,3) if elapsed_since_submission is not None else None,'worker_execute_ms':round((time.monotonic()-started)*1000,3),'attempt':row['attempt']}
            outcome=repository.finish(identifier,row['attempt'],result=result)
        except repository.LostLease:
            outcome='lease_lost'
            logging.getLogger(__name__).warning('Discarded stale job attempt')
        except Exception as exc:
            try:
                message=str(exc.detail) if isinstance(exc,HTTPException) else '작업을 완료하지 못했습니다. 서버 로그와 자원을 확인해 주세요.'
                outcome=repository.finish(identifier,row['attempt'],error=message,retry=not isinstance(exc,HTTPException) or exc.status_code>=500)
            except repository.LostLease:
                outcome='lease_lost'
                logging.getLogger(__name__).debug('Lease lost before recording job failure: %s',identifier)
            logging.getLogger(__name__).exception('Job attempt failed')
        finally:
            stop.set();thread.join(timeout=5)
            event('job.attempt',started,outcome,job_id=identifier,attempt=row['attempt'],kind=row['kind'])
            shutil.rmtree(working,onexc=lambda function,path,exc:logging.getLogger(__name__).warning('Could not remove job working directory entry %s: %s',path,exc))


# A worker deployment becomes ready only after Celery has connected and started consumers.
from celery import signals
from pathlib import Path


def marker(): return Path(os.environ.get('DATA_VIZ_DATA_DIR','/scratch/data'))/'.worker-ready'


@signals.worker_init.connect
def starting(**_):
    from .. import models
    try: models.signing_key()
    except Exception as exc: raise SystemExit('Model signing key is required before starting workers') from exc
    marker().unlink(missing_ok=True)


@signals.worker_ready.connect
def ready(**_):
    path=marker();path.parent.mkdir(parents=True,exist_ok=True);path.write_text('ready')


@signals.worker_shutting_down.connect
def stopping(**_): marker().unlink(missing_ok=True)
