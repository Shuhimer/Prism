"""Cached runtime dependencies with the current checkout mounted read-only.

This is not a fresh image-build or Kubernetes deployment acceptance.
"""
import os,shutil
import pytest
from pathlib import Path
import httpx
from ..support.local_services import container,eventually,docker

ROOT=Path(__file__).resolve().parents[3]

def test_readonly_nonroot_runtime(tmp_path):
    image=os.environ.get('PRISM_QA_RUNTIME_IMAGE','prism:local')
    # vfs copies whole runtime layers for each container. Check before Docker can
    # exhaust storage needed by the source checkout and the other test services.
    if not docker('image','inspect','--format','{{.Id}}',image,check=False).startswith('sha256:'):
        pytest.skip('Build prism:local or set PRISM_QA_RUNTIME_IMAGE to a cached app image')
    driver=docker('info','--format','{{.Driver}}')
    minimum=(8 if driver=='vfs' else 2)*1024**3
    if shutil.disk_usage(ROOT).free<minimum:
        pytest.skip(f'Runtime acceptance requires {minimum//1024**3} GiB free for Docker {driver}')
    bundle=tmp_path/'bundle';bundle.mkdir()
    shutil.copytree(ROOT/'backend/app',bundle/'app',ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT/'frontend/dist',bundle/'web')
    for path in [bundle,*bundle.rglob('*')]:path.chmod(0o755 if path.is_dir() else 0o644)
    options=('--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/scratch:rw,size=536870912,uid=10001,gid=10001','--tmpfs','/tmp:rw,size=67108864,uid=10001,gid=10001','--mount',f'type=bind,src={bundle}/app,dst=/app/app,readonly','--mount',f'type=bind,src={bundle}/web,dst=/app/frontend/dist,readonly')
    environment={'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':'/scratch/data','TMPDIR':'/tmp'}
    environment.update({name:'' for name in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY','http_proxy','https_proxy','all_proxy','no_proxy')})
    with container(tmp_path,image,8000,options=options,environment=environment,memory='1g') as (name,port):
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=20) as api:
            def ready():assert api.get('/api/ready').status_code==200
            eventually(ready,service=name)
            assert api.get('/api/capabilities').json()['mode']=='local'
            response=api.post('/api/datasets',files={'file':('runtime.csv',b'time,amount\n20261015135204,1.5\n20261016135204,2.5\n')})
            assert response.status_code==200,response.text
            dataset=response.json();assert dataset['rows']==2
            assert dataset['columns'][0]['dtype'].upper()=='TIMESTAMP'
            download=api.get('/api/datasets/'+dataset['id']+'/export',params={'format':'parquet'})
            assert download.status_code==200 and download.content.startswith(b'PAR1')
