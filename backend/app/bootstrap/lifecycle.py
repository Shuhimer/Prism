"""Process startup/shutdown; workers do not import the HTTP application."""
from contextlib import asynccontextmanager
from .. import models, jobs, storage
from ..cluster.context import enabled


@asynccontextmanager
async def lifespan(app):
    import os
    if os.environ.get("DATA_VIZ_MODE","local") not in {"local","cluster"}: raise RuntimeError("Invalid DATA_VIZ_MODE")
    if enabled(): models.signing_key()
    jobs.recover_interrupted()
    from .. import managed_sources
    stop=None;thread=None
    if not enabled():
        import threading
        managed_sources.recover_local()
        stop=threading.Event()
        thread=threading.Thread(target=managed_sources.local_scheduler,args=(stop,storage.catalog_path()),daemon=True)
        thread.start()
    try: yield
    finally:
        if stop: stop.set();thread.join(timeout=2)
