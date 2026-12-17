"""Start a disposable loopback API for browser acceptance scripts."""
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx


BACKEND = Path(__file__).resolve().parents[1] / 'backend'


@contextmanager
def local_api(env, log, *, port=0, readiness='/api/ready'):
    # Give Uvicorn the already-bound listener to avoid races between suites.
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(('127.0.0.1', port))
        listener.listen()
        url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        fd = listener.fileno()
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(BACKEND), '--fd', str(fd)],
            pass_fds=(fd,), env=env, stdout=log, stderr=log,
        )
    try:
        deadline = time.monotonic() + 30
        with httpx.Client(base_url=url, trust_env=False, timeout=1) as client:
            while time.monotonic() < deadline:
                if (code := process.poll()) is not None:
                    raise RuntimeError(f'Disposable API exited with code {code}. See {log.name}.')
                try:
                    if client.get(readiness).is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.1)
            else:
                raise TimeoutError(f'Disposable API did not become ready at {readiness}. See {log.name}.')
        yield url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
