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


if __name__=='__main__':
    if '--child' in sys.argv:
        child()
    else:
        spec=json.loads(Path('/input/spec.json').read_text())
        # The parent owns the deadline; arbitrary user code runs in a child.
        with open('/tmp/user.log','wb') as log:
            resource.setrlimit(resource.RLIMIT_FSIZE,(min(spec['max_output_bytes'],1024*1024),spec['max_output_bytes']))
            try:
                process=subprocess.run([sys.executable,'-I',__file__,'--child'],stdout=log,stderr=log,timeout=spec['timeout_seconds'])
                status={'ok':process.returncode==0,'error':None if process.returncode==0 else 'Python 전처리에 실패했습니다. result와 코드·자료형·메모리 한도를 확인하세요.'}
            except subprocess.TimeoutExpired: status={'ok':False,'error':'Python 실행 제한 시간을 초과했습니다.'}
        if not status['ok']:
            with open('/tmp/user.log','rb') as log:
                log.seek(max(0,os.fstat(log.fileno()).st_size-2000))
                tail=log.read(2000).decode('utf-8',errors='replace').strip()
                if tail:
                    status['error']=tail.splitlines()[-1][:350]+'\n'+status['error']
        Path('/output/status.json').write_text(json.dumps(status))
        sys.exit(0 if status['ok'] else 1)
