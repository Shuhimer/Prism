"""Runs only inside the isolated preparation container, never the service process."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys


def child():
    import pandas as pd
    import polars as pl
    spec=json.loads(Path('/input/spec.json').read_text())
    resource.setrlimit(resource.RLIMIT_FSIZE,(spec['max_output_bytes'],spec['max_output_bytes']))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    # No service keys, proxy credentials, or Kubernetes token in the user process.
    os.environ.clear()
    os.environ.update(HOME='/tmp',TMPDIR='/tmp',POLARS_MAX_THREADS='2',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    scope={'__name__':'__preparation__','pl':pl,'pd':pd,'df':pl.scan_parquet('/input/source.parquet')}
    exec(compile(Path('/input/code.py').read_text(),'<preparation>','exec'),scope)
    result=scope.get('result')
    if isinstance(result,pd.DataFrame): result=pl.from_pandas(result)
    if isinstance(result,pl.DataFrame): result=result.lazy()
    if not isinstance(result,pl.LazyFrame): raise ValueError('result에 Polars LazyFrame/DataFrame 또는 pandas DataFrame을 지정하세요.')
    if spec['preview']: result=result.head(spec.get("preview_limit",100))
    schema=result.collect_schema()
    if not schema or any(dtype.is_nested() or dtype==pl.Object for dtype in schema.values()): raise ValueError('결과는 중첩되지 않은 표여야 합니다.')
    result.sink_parquet('/output/result.parquet',compression='zstd',engine='streaming')


def open_regular(path, maximum):
    """No symlinks, FIFOs, devices or unbounded files from the user mount."""
    import stat
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size>maximum:
            raise ValueError('Invalid output file')
        return os.fdopen(fd,'rb')
    except BaseException:
        os.close(fd)
        raise


def copy_bounded(source, destination, maximum):
    total=0
    while chunk:=source.read(65536):
        total+=len(chunk)
        if total>maximum: raise ValueError('Output limit exceeded')
        destination.write(chunk)


def read_output(filename,maximum):
    if filename not in {'result.parquet','status.json'} or maximum<1:
        raise ValueError('Invalid output request')
    with open_regular(Path('/output')/filename,maximum) as source:
        copy_bounded(source,sys.stdout.buffer,maximum)


def export_file(source,destination,maximum):
    staging=destination.with_name(destination.name+'.partial')
    try:
        with open_regular(source,maximum) as incoming, staging.open('xb') as output:
            copy_bounded(incoming,output,maximum)
        os.replace(staging,destination)
    finally:
        staging.unlink(missing_ok=True)


def ready():
    try:
        with open_regular('/output/.done',1) as marker:
            return marker.read(2)==b'1'
    except (OSError,ValueError):
        return False


def export(maximum,seconds):
    import time
    deadline=time.monotonic()+seconds
    while not ready():
        if time.monotonic()>=deadline: raise TimeoutError('Preparation did not finish')
        time.sleep(.1)
    # The marker and status are untrusted. They authorize no extra paths/bytes.
    export_file(Path('/output/status.json'),Path('/export/status.json'),8192)
    with open_regular('/export/status.json',8192) as handle:
        status=json.load(handle)
    if isinstance(status,dict) and status.get('ok') is True:
        export_file(Path('/output/result.parquet'),Path('/export/result.parquet'),maximum)


def atomic_metadata(name,value):
    import tempfile
    with tempfile.NamedTemporaryFile(dir='/output',delete=False) as handle:
        temporary=handle.name
        handle.write(value)
    try: os.replace(temporary,Path('/output')/name)
    finally: Path(temporary).unlink(missing_ok=True)


def run():
    import time
    spec=json.loads(Path('/input/spec.json').read_text())
    status={'ok':False,'error':'Python execution failed.'}
    try:
        # A parent-owned deadline remains effective when user Python alters timers.
        with open('/tmp/user.log','wb') as log:
            resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,max(spec['max_output_bytes'],1024*1024)))
            try:
                process=subprocess.run([sys.executable,'-I',__file__,'--child'],stdout=log,stderr=log,timeout=spec['timeout_seconds'])
                status={'ok':process.returncode==0,'error':None if process.returncode==0 else 'Python 전처리에 실패했습니다. result와 코드·자료형·메모리 한도를 확인하세요.'}
            except subprocess.TimeoutExpired:
                status={'ok':False,'error':'Python 실행 제한 시간을 초과했습니다.'}
        if not status['ok']:
            try:
                with open_regular('/tmp/user.log',1024*1024) as log:
                    log.seek(max(0,os.fstat(log.fileno()).st_size-2000))
                    tail=log.read(2000).decode('utf-8',errors='replace').strip()
                    if tail: status['error']=tail.splitlines()[-1][:350]+'\n'+status['error']
            except (OSError,ValueError): pass
    finally:
        try:
            atomic_metadata('status.json',json.dumps(status).encode())
        finally:
            atomic_metadata('.done',b'1')
    if '--hold' in sys.argv:
        # Docker tmpfs survives while PID 1 remains alive for bounded readback.
        deadline=time.monotonic()+90
        while time.monotonic()<deadline: time.sleep(.1)
    return 0 if status['ok'] else 1


if __name__=='__main__':
    if '--child' in sys.argv:
        child()
    elif '--read' in sys.argv:
        read_output(sys.argv[2],int(sys.argv[3]))
    elif '--ready' in sys.argv:
        sys.exit(0 if ready() else 1)
    elif '--export' in sys.argv:
        export(int(sys.argv[2]),int(sys.argv[3]))
    else:
        sys.exit(run())
