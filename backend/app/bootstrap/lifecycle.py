"""Process startup/shutdown; workers do not import the HTTP application."""

from contextlib import asynccontextmanager
from .. import models, jobs, storage
from ..cluster.context import enabled


@asynccontextmanager
async def lifespan(app):
    import logging, os

    if os.environ.get("DATA_VIZ_MODE", "local") not in {"local", "cluster"}:
        raise RuntimeError("Invalid DATA_VIZ_MODE")
    if enabled():
        models.signing_key()
    if enabled():
        jobs.recover_interrupted()
    from .. import managed_sources

    stop = None
    thread = None
    run_thread = None
    if not enabled():
        import threading
        from .. import workspaces
        from ..cluster.context import scope

        for entry in workspaces.local_entries():
            with (
                scope("local", entry["id"]),
                storage.use_catalog(workspaces.local_catalog(entry["id"])),
            ):
                jobs.recover_interrupted()
                try:
                    jobs.sweep_stale_uploads()
                except Exception:
                    logging.getLogger(__name__).warning(
                        "Stale upload sweep failed for workspace %s",
                        entry["id"],
                        exc_info=True,
                    )
                managed_sources.recover_local()
        stop = threading.Event()
        thread = threading.Thread(
            target=managed_sources.local_scheduler,
            args=(stop, storage.catalog_path()),
            daemon=True,
        )
        thread.start()
        from ..agent_runs import local_scheduler

        run_thread = threading.Thread(
            target=local_scheduler, args=(stop, storage.catalog_path()), daemon=True
        )
        run_thread.start()
    try:
        yield
    finally:
        if stop:
            stop.set()
            thread.join(timeout=2)
            if run_thread:
                run_thread.join(timeout=2)
