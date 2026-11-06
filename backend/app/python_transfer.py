"""Bounded transfer from an untrusted container; never extract arbitrary archives."""
import os
from pathlib import Path
import selectors
import subprocess
import time


def read_docker_file(command, name, filename, destination, maximum, timeout=30):
    if filename not in {'result.parquet', 'status.json'} or maximum < 1:
        raise ValueError('Invalid preparation output')
    destination=Path(destination)
    staging=destination.with_name(destination.name+'.partial')
    process=subprocess.Popen(command+['exec',name,'python','-I','/runner/runner.py','--read',filename,str(maximum)],
                             stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    deadline=time.monotonic()+timeout
    try:
        with staging.open('xb') as output, selectors.DefaultSelector() as selector:
            selector.register(process.stdout,selectors.EVENT_READ)
            total=0
            while True:
                remaining=deadline-time.monotonic()
                if remaining <= 0: raise TimeoutError('Preparation output transfer timed out')
                if not selector.select(remaining): raise TimeoutError('Preparation output transfer timed out')
                chunk=os.read(process.stdout.fileno(),65536)
                if not chunk: break
                total+=len(chunk)
                if total > maximum: raise ValueError('Preparation output exceeds limit')
                output.write(chunk)
            if process.wait(timeout=max(.001,deadline-time.monotonic())) != 0:
                raise ValueError('Preparation output is unavailable or invalid')
        os.replace(staging,destination)
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdout.close()
        staging.unlink(missing_ok=True)
