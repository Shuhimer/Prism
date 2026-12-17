"""Opt-in real infrastructure tests; no mocks replace PostgreSQL, RabbitMQ or S3."""
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4
import pytest

ROOT=Path(__file__).resolve().parents[3]

class ClusterHarness(dict):
    def __repr__(self): return '<disposable cluster harness; configuration redacted>'


@pytest.fixture(scope='session')
def cluster(tmp_path_factory):
    if os.environ.get('PRISM_RUN_CLUSTER_TESTS')!='1': pytest.skip('Set PRISM_RUN_CLUSTER_TESTS=1 and start tools/cluster_infra.py up')
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization
    import jwt,httpx
    directory=tmp_path_factory.mktemp('cluster')
    config=json.loads((ROOT/'.cluster-local/env.json').read_text())
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    public=directory/'public.pem';public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    config['PRISM_JWT_PUBLIC_KEY_FILE']=str(public)
    import secrets
    config['PRISM_MODEL_SIGNING_KEY']=secrets.token_hex(32)
    config['PRISM_DIRECT_UPLOAD_ENABLED']='true'
    prompt_workspace='prompt-evidence-'+uuid4().hex
    config['PRISM_AI_NEXT_QUESTION_WORKSPACES']=prompt_workspace
    static_dir=Path(os.environ.get('PRISM_REVIEW_STATIC_DIR',str(ROOT/'frontend/dist'))).resolve()
    if static_dir.exists():config['PRISM_STATIC_DIR']=str(static_dir)
    previous={k:os.environ.get(k) for k in config}
    from app.cluster import db,blobs
    processes=[];logs=[]
    def kill(process):
        if process.poll() is None:
            os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=10)
    try:
        os.environ.update(config)
        stage = "postgres migration"
        last_error = "unknown"
        for _ in range(120):
            try:
                stage = "postgres migration"
                db.migrate()
                stage = "S3 bucket"
                try: blobs.client().head_bucket(Bucket=blobs.bucket())
                except Exception as exc:
                    from botocore.exceptions import ClientError
                    if not isinstance(exc, ClientError) or str(exc.response.get("Error", {}).get("Code")) not in {"404", "NoSuchBucket", "NotFound"}:
                        raise
                    blobs.client().create_bucket(Bucket=blobs.bucket())
                break
            except (ImportError, ValueError, TypeError):
                raise
            except Exception as exc:
                import psycopg
                if isinstance(exc, psycopg.ProgrammingError):
                    raise RuntimeError(f'Permanent readiness failure at {stage}: {type(exc).__name__}') from None
                # Exception text can contain connection strings. Report only stage/type.
                last_error = type(exc).__name__
                time.sleep(.5)
        else: raise RuntimeError(f'Local cluster readiness failed at {stage}: {last_error}')
        def spawn(name,args,extra=None):
            log=(directory/(name+'.log')).open('wb');logs.append(log)
            scratch=directory/name;scratch.mkdir(exist_ok=True)
            env={**os.environ,'DATA_VIZ_DATA_DIR':str(scratch),**(extra or {})}
            process=subprocess.Popen([sys.executable,*args],cwd=ROOT/'backend',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            processes.append(process);return process
        # The disposable AI registry/provider fixture binds exactly this loopback
        # host. Scope access to API, worker and run-coordinating dispatcher test processes;
        # the parent test process retains its own policy.
        from cryptography.fernet import Fernet
        provider_fixture={'PRISM_AI_ALLOWED_HOSTS':'127.0.0.1','PRISM_AI_ENCRYPTION_KEY':Fernet.generate_key().decode('ascii')}
        def worker(name,delay='0',queues='prism.interactive,prism.batch'):
            return spawn(name,[str(ROOT/'backend/tests/cluster/worker.py'),name],{**provider_fixture,'PRISM_TEST_DELAY':delay,'PRISM_TEST_QUEUES':queues})
        api_env = {
            **provider_fixture,
            'PRISM_MCP_ENABLED': '1',
            'PRISM_MCP_ALLOW_ANALYSIS': '1',
            'PRISM_MCP_REQUESTS_PER_MINUTE': '4',
            'PRISM_MCP_SUBMISSIONS_PER_MINUTE': '1',
        }
        api1=spawn('api1',['-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18080'],api_env)
        api2=spawn('api2',['-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18081'],api_env)
        workers=[worker('worker1',queues='prism.interactive'),worker('worker2',queues='prism.batch')]
        dispatcher=spawn('dispatcher',['-m','app.cluster.dispatcher'],provider_fixture)
        dispatcher2=spawn('dispatcher2',['-m','app.cluster.dispatcher'],provider_fixture)
        def token(workspace,subject='user'):
            return jwt.encode({'sub':subject,'workspace':workspace,'iss':config['PRISM_JWT_ISSUER'],'aud':config['PRISM_JWT_AUDIENCE'],'exp':int(time.time())+600},key,algorithm='RS256')
        def client(workspace,port=18080): return httpx.Client(base_url=f'http://127.0.0.1:{port}',headers={'Authorization':'Bearer '+token(workspace)},timeout=20,trust_env=False)
        for port in (18080,18081):
            for _ in range(120):
                try:
                    if httpx.get(f'http://127.0.0.1:{port}/api/ready',trust_env=False).status_code==200: break
                except httpx.HTTPError: pass
                time.sleep(.25)
            else: raise RuntimeError('API startup failed: inspect '+str(directory))
        spec=importlib.util.spec_from_file_location('infra',ROOT/'tools/cluster_infra.py');infra=importlib.util.module_from_spec(spec);spec.loader.exec_module(infra)
        harness=ClusterHarness({'client':client,'token':token,'config':config,'directory':directory,'workers':workers,'worker':worker,'kill':kill,'infra':infra,'prompt_workspace':prompt_workspace})
        yield harness
    finally:
        for process in processes:
            if process.poll() is None: os.killpg(process.pid,signal.SIGTERM)
        deadline=time.monotonic()+10
        for process in processes:
            try: process.wait(timeout=max(.1,deadline-time.monotonic()))
            except subprocess.TimeoutExpired: kill(process)
        for log in logs: log.close()
        if db.pool.cache_info().currsize: db.pool().close()
        db.pool.cache_clear();blobs.client.cache_clear()
        for k,v in previous.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v
