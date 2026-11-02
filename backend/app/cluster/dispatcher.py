"""Run multiple replicas: locked outbox rows publish safely, and expired leases recover."""
import logging
import signal
import threading
from . import db,repository
from .queue import app


def dispatch_once():
    with db.connection() as conn:
        rows=conn.execute('SELECT * FROM prism_outbox WHERE delivered_at IS NULL AND available_at<=now() ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 20').fetchall()
        for row in rows:
            try:
                app.send_task('prism.execute',args=[row['job_id']],queue=row['queue'],retry=False)
                conn.execute('UPDATE prism_outbox SET delivered_at=now() WHERE id=%s',(row['id'],))
            except Exception as exc:
                conn.execute("UPDATE prism_outbox SET attempts=attempts+1,available_at=now()+interval '5 seconds' WHERE id=%s",(row['id'],))
                logging.getLogger(__name__).warning('Broker unavailable (%s); durable outbox retained',type(exc).__name__)
    return len(rows)


def main():
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,lambda *_:stop.set())
    while not stop.is_set():
        try: repository.recover_expired();dispatch_once()
        except Exception: logging.getLogger(__name__).exception('Dispatcher iteration failed')
        stop.wait(1)


if __name__=='__main__': main()
