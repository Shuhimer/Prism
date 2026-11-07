"""Local-only Docker fixtures. Never point these helpers at a remote daemon."""
import os,secrets,socket,subprocess,time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

DOCKER=['docker','--host=unix:///var/run/docker.sock']
def docker(*args,check=True):
    env={k:v for k,v in os.environ.items() if k not in {'DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH'}}
    result=subprocess.run([*DOCKER,*args],env=env,capture_output=True,text=True,timeout=900)
    if check and result.returncode:raise RuntimeError('Local Docker '+args[0]+' failed: '+result.stderr[-500:])
    return (result.stdout+result.stderr if args[0]=='logs' else result.stdout).strip()

def port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));return sock.getsockname()[1]

def password():return 'Qa!'+secrets.token_hex(16)

@contextmanager
def container(root,image,inside,*,environment=None,command=(),options=(),memory='1g',outside_port=None):
    name='prism-local-qa-'+uuid4().hex[:12];outside=outside_port or port()
    env_file=Path(root)/(name+'.env');env_file.write_text('\n'.join(f'{k}={v}' for k,v in (environment or {}).items())+'\n');env_file.chmod(0o600)
    try:
        docker('run','--detach','--name',name,'--memory',memory,'--cpus','2','--env-file',str(env_file),'--publish',f'127.0.0.1:{outside}:{inside}',*options,image,*command)
        yield name,outside
    except BaseException:
        log=Path(root)/(name+'.log')
        log.write_text(docker('logs','--tail','100',name,check=False));log.chmod(0o600)
        raise
    finally:
        try:docker('rm','--force','--volumes',name,check=False)
        finally:env_file.unlink(missing_ok=True)

def eventually(fn,seconds=180,*,service=None):
    end=time.monotonic()+seconds;last='unknown'
    while time.monotonic()<end:
        if service and docker('inspect','--format','{{.State.Running}}',service,check=False)!='true':
            raise RuntimeError('Disposable local service stopped before readiness')
        try:return fn()
        except Exception as exc:last=type(exc).__name__;time.sleep(.5)
    raise RuntimeError('Local service readiness timed out: '+last)

def job(client,response,*,seconds=90):
    assert response.is_success,(response.status_code,response.text[:300])
    value=response.json()
    if response.status_code!=202:return value
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        current=client.get('/api/jobs/'+value['id']).json()
        if current['status'] in {'succeeded','failed','cancelled'}:
            assert current['status']=='succeeded',current.get('error','Failed local QA job')
            result=current['result']
            if result.get('dataset_id'):return client.get('/api/datasets/'+result['dataset_id']).json()
            return result.get('value',result.get('analysis',result))
        time.sleep(.1)
    raise AssertionError('Local QA job timed out')
