"""Run multiple replicas: locked outbox rows publish safely, and expired leases recover."""
import logging
import os
import signal
import threading
import time
from . import db,repository,scheduling,dispatcher_health,component_progress
from .queue import app


def dispatch_once():
    published=0
    for _ in range(20):
        # Commit allocation before broker I/O. Allocate one message at a time so
        # later reservations cannot expire while earlier publishes are blocked.
        with db.connection() as conn:
            rows=scheduling.dispatch_rows(conn,limit=1)
        if not rows: break
        row=rows[0]
        try:
            limit=int(os.environ.get('PRISM_INTERACTIVE_TIME_LIMIT','120') if row['lane']=='interactive' else os.environ.get('PRISM_TASK_TIME_LIMIT','3600'))
            streaming_ai=row['kind'] in {'agent_chat','agent_insight','agent_prompts'}
            app.send_task('prism.execute_ai' if streaming_ai else 'prism.execute',args=[row['job_id']],queue=row['queue'],retry=False,time_limit=0 if streaming_ai else limit)
        except Exception as exc:
            with db.connection() as conn:
                scheduling.release(conn,row['job_id'])
                conn.execute("UPDATE prism_outbox SET attempts=attempts+1,available_at=now()+interval '5 seconds' WHERE id=%s AND delivered_at IS NULL",(row['outbox_id'],))
            logging.getLogger(__name__).warning('Broker unavailable (%s); durable outbox retained',type(exc).__name__)
        else:
            # A crash after publish remains an at-least-once delivery; the job
            # claim fence makes redelivery safe after the reservation expires.
            with db.connection() as conn:
                conn.execute('UPDATE prism_outbox SET delivered_at=now() WHERE id=%s',(row['outbox_id'],))
        published+=1
    return published


def run_iteration(retention=False):
    from .. import activity,report_delivery,agent_runs
    phases=[repository.recover_expired,dispatch_once,agent_runs.tick]
    if retention: phases.extend([activity.tick,report_delivery.tick])
    for phase in phases:
        try: phase()
        except Exception:
            logging.getLogger(__name__).exception('Dispatcher phase failed: %s.%s',phase.__module__,phase.__name__)


def source_scheduler(stop):
    from .. import managed_sources
    interval=max(1,float(os.environ.get('PRISM_SOURCE_SCHEDULE_SECONDS','5')))
    while not stop.is_set():
        try:
            try:component_progress.mark('running')
            except Exception:logging.getLogger(__name__).warning('Source progress recording unavailable')
            managed_sources.tick()
        except Exception:
            try:component_progress.mark('failed')
            except Exception:pass
            logging.getLogger(__name__).exception('Managed source scheduler iteration failed')
        else:
            try:component_progress.mark('succeeded')
            except Exception:logging.getLogger(__name__).warning('Source progress recording unavailable')
        stop.wait(interval)


def main():
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,lambda *_:stop.set())
    dispatcher_health.clear()
    scheduler=threading.Thread(target=source_scheduler,args=(stop,),name='managed-source-scheduler',daemon=True)
    scheduler.start()
    next_retention=0.0
    try:
        while not stop.is_set():
            retention=time.monotonic()>=next_retention
            run_iteration(retention=retention)
            # Broker/DB errors are isolated by run_iteration: a live retry loop
            # remains healthy during dependency outages instead of restarting.
            dispatcher_health.beat()
            if retention: next_retention=time.monotonic()+60
            stop.wait(1)
    finally:
        stop.set()
        dispatcher_health.clear()
        scheduler.join(timeout=2)


if __name__=='__main__': main()
