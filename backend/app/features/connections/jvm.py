"""Serialize embedded JVM startup while leaving service signals to Python."""
from threading import Lock

_start_lock=Lock()


def ensure_jvm(jar):
    import jpype
    with _start_lock:
        if not jpype.isJVMStarted():
            # A Java SIGTERM handler can bypass uvicorn/Celery's graceful shutdown.
            # Local connector requests may also reach first use concurrently.
            jpype.startJVM('-Xrs',classpath=[str(jar)],convertStrings=True,interrupt=False)
        else:
            jpype.addClassPath(str(jar))
    return jpype
