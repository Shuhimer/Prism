"""Run multiple replicas: locked outbox rows publish safely, and expired leases recover."""
import logging
import os
import signal
import threading
import time
from . import db,repository,scheduling
from .queue import app


def dispatch_once():
    with db.connection() as conn:
        rows=scheduling.dispatch_rows(conn)
        for row in rows:
            try:
                limit=int(os.environ.get('PRISM_INTERACTIVE_TIME_LIMIT','120') if row['lane']=='interactive' else os.environ.get('PRISM_TASK_TIME_LIMIT','3600'))
                streaming_ai=row['kind'] in {'agent_chat','agent_insight','agent_prompts'}
                app.send_task('prism.execute_ai' if streaming_ai else 'prism.execute',args=[row['job_id']],queue=row['queue'],retry=False,time_limit=0 if streaming_ai else limit)
                conn.execute('UPDATE prism_outbox SET delivered_at=now() WHERE id=%s',(row['outbox_id'],))
            except Exception as exc:
                scheduling.release(conn,row['job_id'])
                conn.execute("UPDATE prism_outbox SET attempts=attempts+1,available_at=now()+interval '5 seconds' WHERE id=%s",(row['outbox_id'],))
                logging.getLogger(__name__).warning('Broker unavailable (%s); durable outbox retained',type(exc).__name__)
    return len(rows)


def main():
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,lambda *_:stop.set())
    next_retention=0.0
    while not stop.is_set():
        try:
            from .. import managed_sources
            repository.recover_expired();managed_sources.tick();dispatch_once()
            if time.monotonic()>=next_retention:
                from .. import activity,report_delivery
                activity.tick();report_delivery.tick();next_retention=time.monotonic()+60
        except Exception: logging.getLogger(__name__).exception('Dispatcher iteration failed')
        stop.wait(1)


if __name__=='__main__': main()
