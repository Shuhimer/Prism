"""Launch untrusted Python in an isolated Docker container or Kubernetes Job.

Never fall back to exec/subprocess user Python in an API or Celery process.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import time
from uuid import uuid4
import polars as pl
from fastapi import HTTPException
from . import storage, polars_engine as pe


def configuration():
    backend=os.environ.get('PRISM_PYTHON_PREP_BACKEND','disabled')
    image=os.environ.get('PRISM_PYTHON_PREP_IMAGE','')
    configured=backend in {'docker','kubernetes'} and bool(image)
    if backend=='kubernetes': configured=configured and bool(os.environ.get('PRISM_PYTHON_PREP_PVC')) and bool(os.environ.get('PRISM_PYTHON_PREP_ROOT'))
    return {'enabled':configured,'backend':backend,'image':image}


def require_enabled():
    config=configuration()
    if not config['enabled']: raise HTTPException(503,'관리자가 격리 Python 실행 환경을 설정해야 합니다. GUI 전처리는 바로 사용할 수 있습니다.')
    return config


def docker_run(folder,seconds):
    config=require_enabled();name='prism-prep-'+uuid4().hex
    maximum=json.loads((Path(folder)/'input/spec.json').read_text())['max_output_bytes']
    command=['docker','--host',os.environ.get('PRISM_PYTHON_DOCKER_HOST','unix:///var/run/docker.sock')]
    def invoke(args,timeout=30):
        return subprocess.run(command+args,capture_output=True,text=True,timeout=timeout,check=False)
    args=['run','--detach','--name',name,'--network','none','--read-only','--cap-drop','ALL',
          '--security-opt','no-new-privileges','--pids-limit','64','--memory',os.environ.get('PRISM_PYTHON_PREP_MEMORY','2g'),
          '--memory-swap',os.environ.get('PRISM_PYTHON_PREP_MEMORY','2g'),'--cpus','2','--user','10001:10001',
          '--log-driver','none','--tmpfs','/tmp:rw,noexec,nosuid,size=268435456',
          '--mount',f'type=bind,src={folder}/input,dst=/input,readonly',
          '--tmpfs',f'/output:rw,noexec,nosuid,nodev,size={maximum+1024**2},nr_inodes=4096,uid=10001,gid=10001,mode=0700']
    # Docker client defaults can inject host proxy credentials; deny those too.
    for key in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY','http_proxy','https_proxy','all_proxy','no_proxy'):
        args+=['--env',key+'=']
    try:
        launched=invoke(args+[config['image'],'--hold'])
        if launched.returncode: raise HTTPException(503,'격리 Python 컨테이너를 시작하지 못했습니다. 관리자 설정을 확인하세요.')
        deadline=time.monotonic()+seconds+15
        while time.monotonic()<deadline:
            ready=invoke(['exec',name,'python','-I','/runner/runner.py','--ready'],timeout=5)
            if ready.returncode==0: break
            running=invoke(['inspect','--format','{{.State.Running}}',name],timeout=5)
            if running.returncode or running.stdout.strip()!='true': return False
            time.sleep(.1)
        else: raise HTTPException(408,'Python 실행 제한 시간을 초과했습니다.')
        from .python_transfer import read_docker_file
        read_docker_file(command,name,'status.json',Path(folder)/'output/status.json',8192)
        status=json.loads((Path(folder)/'output/status.json').read_text())
        if not isinstance(status,dict) or status.get('ok') is not True: return False
        read_docker_file(command,name,'result.parquet',Path(folder)/'output/result.parquet',maximum)
        return True
    except (subprocess.TimeoutExpired,TimeoutError): raise HTTPException(408,'Python 실행 제한 시간을 초과했습니다.') from None
    except ValueError: raise HTTPException(422,'Python output is invalid or exceeds its transfer limit.') from None
    except OSError: raise HTTPException(503,'격리 Python 실행기를 사용할 수 없습니다.') from None
    finally:
        try: invoke(['rm','--force',name])
        except (OSError,subprocess.TimeoutExpired): pass


def kubernetes_job(folder,seconds):
    import requests
    config=require_enabled()
    namespace=os.environ.get('PRISM_PYTHON_PREP_NAMESPACE','default')
    pvc=os.environ.get('PRISM_PYTHON_PREP_PVC','')
    if not pvc: raise HTTPException(503,'Python 실행용 공유 PVC가 설정되지 않았습니다.')
    name='prism-prep-'+uuid4().hex
    maximum=json.loads((Path(folder)/'input/spec.json').read_text())['max_output_bytes']
    root=Path(os.environ['PRISM_PYTHON_PREP_ROOT']).resolve()
    relative=folder.relative_to(root).as_posix()
    sa=Path('/var/run/secrets/kubernetes.io/serviceaccount')
    base='https://'+os.environ['KUBERNETES_SERVICE_HOST']+':'+os.environ.get('KUBERNETES_SERVICE_PORT_HTTPS','443')
    session=requests.Session();session.trust_env=False
    session.headers['Authorization']='Bearer '+(sa/'token').read_text().strip()
    session.verify=str(sa/'ca.crt')
    endpoint=f'{base}/apis/batch/v1/namespaces/{namespace}/jobs'
    spec={'apiVersion':'batch/v1','kind':'Job','metadata':{'name':name,'labels':{'prism-python-preparation':'true'}},'spec':{
        'backoffLimit':0,'activeDeadlineSeconds':seconds+30,'ttlSecondsAfterFinished':300,
        'template':{'metadata':{'labels':{'prism-python-preparation':'true'}},'spec':{
            'automountServiceAccountToken':False,'restartPolicy':'Never','shareProcessNamespace':False,
            'securityContext':{'runAsNonRoot':True,'runAsUser':10001,'runAsGroup':10001,'fsGroup':10001,'fsGroupChangePolicy':'OnRootMismatch','seccompProfile':{'type':'RuntimeDefault'}},
            'containers':[{'name':'python','image':config['image'],
                'securityContext':{'allowPrivilegeEscalation':False,'readOnlyRootFilesystem':True,'capabilities':{'drop':['ALL']}},
                'resources':{'requests':{'cpu':'250m','memory':'256Mi'},'limits':{'cpu':'2','memory':os.environ.get('PRISM_PYTHON_PREP_MEMORY','2Gi'),'ephemeral-storage':'1Gi'}},
                'volumeMounts':[{'name':'data','mountPath':'/input','subPath':relative+'/input','readOnly':True},
                                {'name':'scratch','mountPath':'/output'}, {'name':'tmp','mountPath':'/tmp'}]},
                {'name':'export','image':config['image'],'args':['--export',str(maximum),str(seconds+10)],
                 'securityContext':{'allowPrivilegeEscalation':False,'readOnlyRootFilesystem':True,'capabilities':{'drop':['ALL']}},
                 'resources':{'requests':{'cpu':'50m','memory':'32Mi'},'limits':{'cpu':'1','memory':'128Mi'}},
                 'volumeMounts':[{'name':'scratch','mountPath':'/output','readOnly':True},
                                 {'name':'data','mountPath':'/export','subPath':relative+'/output'}]}],
            'volumes':[{'name':'data','persistentVolumeClaim':{'claimName':pvc}},{'name':'tmp','emptyDir':{'medium':'Memory','sizeLimit':'256Mi'}},
                       {'name':'scratch','emptyDir':{'medium':'Memory','sizeLimit':str(maximum+1024**2)}}]}}}}
    runtime=os.environ.get('PRISM_PYTHON_PREP_RUNTIME_CLASS')
    if runtime: spec['spec']['template']['spec']['runtimeClassName']=runtime
    pull_secrets=json.loads(os.environ.get('PRISM_PYTHON_PREP_IMAGE_PULL_SECRETS','[]'))
    if pull_secrets: spec['spec']['template']['spec']['imagePullSecrets']=pull_secrets
    created=False
    try:
        response=session.post(endpoint,json=spec,timeout=15)
        if response.status_code!=201: raise HTTPException(503,'격리 Python Job을 생성하지 못했습니다.')
        created=True;deadline=time.monotonic()+seconds+60
        while time.monotonic()<deadline:
            response=session.get(endpoint+'/'+name,timeout=15)
            if response.status_code!=200: raise HTTPException(503,'Python Job 상태를 확인하지 못했습니다.')
            status=response.json().get('status',{})
            if status.get('succeeded'): return True
            if status.get('failed'): return False
            time.sleep(.5)
        raise HTTPException(408,'Python Job 제한 시간을 초과했습니다.')
    except requests.RequestException: raise HTTPException(503,'Python Job 실행 서비스에 연결하지 못했습니다.') from None
    finally:
        if created:
            try: session.delete(endpoint+'/'+name,json={'propagationPolicy':'Foreground'},timeout=15)
            except requests.RequestException: pass
        session.close()


@contextmanager
def python_frame(source,spec,preview):
    config=require_enabled()
    if not spec.code.strip(): raise HTTPException(422,'Python 코드를 입력하세요.')
    root=Path(os.environ.get('PRISM_PYTHON_PREP_ROOT',str(storage.catalog_path().parent/'python-preparation')))
    root.mkdir(parents=True,exist_ok=True)
    maximum=int(os.environ.get('PRISM_PYTHON_PREP_MAX_BYTES',str(1024**3)))
    # The random per-run directory is never selected by client-provided paths.
    with tempfile.TemporaryDirectory(prefix='run-',dir=root) as tmp:
        folder=Path(tmp).resolve();inp=folder/'input';out=folder/'output';inp.mkdir();out.mkdir()
        if preview: source=source.head(1000)
        if not pe.SLOTS.acquire(timeout=120): raise HTTPException(503,'전처리 대기열이 가득 찼습니다.')
        try: source.sink_parquet(inp/'source.parquet',compression='zstd',engine='streaming')
        finally: pe.SLOTS.release()
        (inp/'code.py').write_text(spec.code)
        (inp/'spec.json').write_text(json.dumps({'timeout_seconds':spec.timeout_seconds,'preview':preview,'preview_limit':1000,'max_output_bytes':maximum}))
        # Mount roots are private random directories on the host; the isolated
        # non-root UID must be able to read the files inside its read-only mount.
        inp.chmod(0o755)
        for item in inp.iterdir(): item.chmod(0o644)
        runner=docker_run if config['backend']=='docker' else kubernetes_job
        ok=runner(folder,spec.timeout_seconds)
        path=out/'result.parquet'
        if not ok:
            message='Python 전처리에 실패했거나 실행 한도를 초과했습니다. 코드·result·자료형을 확인하세요. 원본은 유지됩니다.'
            status_path=out/'status.json'
            if status_path.is_file() and not status_path.is_symlink():
                try:
                    with status_path.open() as handle: status=json.loads(handle.read(8192))
                    if isinstance(status,dict) and isinstance(status.get('error'),str): message=status['error'][:2500]
                except (OSError,ValueError): pass
            raise HTTPException(422,message)
        if not path.exists() or path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_size>maximum:
            raise HTTPException(422,'허용된 크기의 결과 Parquet 파일이 필요합니다.')
        frame=pl.scan_parquet(path);schema=frame.collect_schema()
        if not schema or any(dtype.is_nested() or dtype==pl.Object for dtype in schema.values()): raise HTTPException(422,'결과는 중첩되지 않은 표여야 합니다.')
        yield frame


def run_python(identifier,physical,spec,preview):
    with python_frame(pe.source(identifier),spec,preview) as frame:
        from .preparation import finish_frame
        return finish_frame(identifier,physical,spec,frame,preview)
