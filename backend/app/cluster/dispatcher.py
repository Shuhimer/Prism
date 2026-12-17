"""Run multiple replicas: locked outbox rows publish safely, and expired leases recover."""
import logging
import os
import signal
import threading
import time
import psycopg
from . import db,repository,scheduling,dispatcher_health,component_progress
from .queue import app
from ..infrastructure.tracing import RequestTrace, event


def dispatch_once():
    published=0
    for _ in range(20):
        # Commit allocation before broker I/O. Allocate one message at a time so
        # later reservations cannot expire while earlier publishes are blocked.
        with db.connection() as conn:
            rows=scheduling.dispatch_rows(conn,limit=1)
        if not rows: break
        row=rows[0]
        started=time.monotonic()
        outcome='error'
        try:
            limit=int(os.environ.get('PRISM_INTERACTIVE_TIME_LIMIT','120') if row['lane']=='interactive' else os.environ.get('PRISM_TASK_TIME_LIMIT','3600'))
            streaming_ai=row['kind'] in {'agent_chat','agent_insight','agent_prompts'}
            app.send_task('prism.execute_ai' if streaming_ai else 'prism.execute',args=[row['job_id']],queue=row['queue'],retry=False,time_limit=0 if streaming_ai else limit)
        except Exception as exc:
            with db.connection() as conn:
                scheduling.release(conn,row['job_id'],expires_at=row['reservation_expiry'])
                conn.execute("UPDATE prism_outbox SET attempts=attempts+1,available_at=now()+interval '5 seconds' WHERE id=%s AND delivered_at IS NULL",(row['outbox_id'],))
            logging.getLogger(__name__).warning('Broker unavailable (%s); durable outbox retained',type(exc).__name__)
        else:
            # A crash after publish remains an at-least-once delivery; the job
            # claim fence makes redelivery safe after the reservation expires.
            with db.connection() as conn:
                conn.execute('UPDATE prism_outbox SET delivered_at=now() WHERE id=%s AND delivered_at IS NULL',(row['outbox_id'],))
            outcome='published'
        finally:
            event('job.dispatch',started,outcome,job_id=row['job_id'],kind=row['kind'],
                  attempt=row.get('attempt',0)+1,trace=RequestTrace(row.get('request_id'),row.get('request_route')))
        published+=1
    return published


def run_phase(phase):
    try:
        phase()
    except Exception:
        logging.getLogger(__name__).exception('Dispatcher phase failed: %s.%s', phase.__module__, phase.__name__)


def run_iteration(retention=False):
    from .. import activity,report_delivery,agent_runs
    phases=[repository.recover_expired,dispatch_once,agent_runs.tick]
    if retention: phases.extend([activity.tick,report_delivery.tick])
    for phase in phases:
        run_phase(phase)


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


def listen_for_dispatch():
    # LISTEN belongs to a dedicated, autocommit session. Never hold a pool
    # connection or transaction while waiting for notifications.
    conn = psycopg.connect(os.environ['PRISM_DATABASE_URL'], autocommit=True,
                           connect_timeout=5, application_name='prism-dispatch-listener')
    try:
        conn.execute('LISTEN prism_dispatch')
    except BaseException:
        conn.close()
        raise
    return conn


def dispatch_loop(stop):
    log = logging.getLogger(__name__)
    listener = None
    next_poll = 0.0
    next_retention = 0.0
    try:
        while not stop.is_set():
            now = time.monotonic()
            if now >= next_poll:
                if listener is None:
                    try:
                        listener = listen_for_dispatch()
                    except psycopg.Error:
                        log.warning('Dispatch notifications unavailable; polling the outbox')
                # Scan after LISTEN commits, including after reconnect, to
                # pick up work that committed before the subscription.
                retention = now >= next_retention
                run_iteration(retention=retention)
                # Polling also covers future retries, expired leases and missed notifications.
                dispatcher_health.beat()
                next_poll = time.monotonic() + 1
                if retention:
                    next_retention = time.monotonic() + 60
            else:
                run_phase(dispatch_once)
            timeout = max(0, next_poll - time.monotonic())
            if listener is not None and timeout and not stop.is_set():
                try:
                    # Consume the packet as one wakeup, regardless of how many
                    # transactions committed while this replica was dispatching.
                    for _ in listener.notifies(timeout=timeout, stop_after=1):
                        pass
                    continue
                except psycopg.Error:
                    log.warning('Dispatch notification connection lost; polling the outbox')
                    listener.close()
                    listener = None
            stop.wait(timeout)
    finally:
        if listener is not None:
            listener.close()


def main():
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,lambda *_:stop.set())
    dispatcher_health.clear()
    scheduler=threading.Thread(target=source_scheduler,args=(stop,),name='managed-source-scheduler',daemon=True)
    scheduler.start()
    try:
        dispatch_loop(stop)
    finally:
        stop.set()
        dispatcher_health.clear()
        scheduler.join(timeout=2)


if __name__=='__main__': main()
