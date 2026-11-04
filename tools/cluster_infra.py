"""Disposable local integration services. Credentials stay in an ignored, mode-0600 file."""
import json,os,secrets,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.cluster-local'
NAMES=['prism-test-postgres','prism-test-rabbit','prism-test-s3']

def docker(*args):
    env={k:v for k,v in os.environ.items() if k not in {'DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH'}}
    result=subprocess.run(['docker','--host=unix:///var/run/docker.sock',*args],env=env,capture_output=True,text=True)
    if result.returncode: raise RuntimeError(result.stderr[-1500:])
    return (result.stdout+result.stderr if args and args[0]=='logs' else result.stdout).strip()


def up():
    STATE.mkdir(mode=0o700,exist_ok=True)
    if (STATE/'env.json').exists():
        try: running=docker('inspect','--format','{{.State.Running}}',*NAMES).splitlines()
        except RuntimeError: running=[]
        if len(running)==len(NAMES) and all(value=='true' for value in running):return
        raise RuntimeError('Disposable service state is stale. Run tools/cluster_infra.py down, then up; existing state was preserved.')
    password=secrets.token_hex(24)
    iam=STATE/'s3.json'
    iam.write_text(json.dumps({'identities':[{'name':'prism-local','credentials':[{'accessKey':'prism-local','secretKey':password}],'actions':['Admin','Read','Write','List','Tagging']}]}));iam.chmod(0o600)
    services=[(NAMES[0],'postgres:17-alpine',['POSTGRES_USER=prism','POSTGRES_PASSWORD='+password,'POSTGRES_DB=prism'],['-p','127.0.0.1:15432:5432'],[]),
      (NAMES[1],'rabbitmq:4.1-management-alpine',['RABBITMQ_DEFAULT_USER=prism','RABBITMQ_DEFAULT_PASS='+password],['-p','127.0.0.1:15672:5672','-p','127.0.0.1:15673:15672'],[]),
      (NAMES[2],'chrislusf/seaweedfs:3.85',[],['-p','127.0.0.1:19000:9000','--mount','type=bind,src='+str(iam)+',dst=/etc/prism-s3.json,readonly'],['server','-s3','-s3.port=9000','-s3.config=/etc/prism-s3.json','-dir=/data','-volume.max=100','-master.volumeSizeLimitMB=64','-ip=127.0.0.1','-ip.bind=0.0.0.0'])]
    try:
        for name,image,values,ports,args in services:
            envfile=STATE/(name+'.env');envfile.write_text('\n'.join(values)+'\n');envfile.chmod(0o600)
            docker('run','-d','--name',name,'--env-file',str(envfile),*ports,image,*args)
        config={'DATA_VIZ_MODE':'cluster','PRISM_MODEL_SIGNING_KEY':secrets.token_hex(32),'PRISM_DATABASE_URL':f'postgresql://prism:{password}@127.0.0.1:15432/prism','PRISM_BROKER_URL':f'amqp://prism:{password}@127.0.0.1:15672//','PRISM_S3_ENDPOINT':'http://127.0.0.1:19000','PRISM_S3_PUBLIC_ENDPOINT':'http://127.0.0.1:19000','PRISM_S3_BUCKET':'prism-tests','PRISM_S3_ADDRESSING_STYLE':'path','AWS_ACCESS_KEY_ID':'prism-local','AWS_SECRET_ACCESS_KEY':password,'AWS_DEFAULT_REGION':'us-east-1','PRISM_JWT_ISSUER':'https://issuer.prism.test','PRISM_JWT_AUDIENCE':'prism','PRISM_PUBLIC_ORIGIN':'http://127.0.0.1:18080','PRISM_JOB_LEASE_SECONDS':'9','PRISM_TASK_TIME_LIMIT':'120','POLARS_MAX_THREADS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
        path=STATE/'env.json';path.write_text(json.dumps(config));path.chmod(0o600)
    except Exception:
        down();raise


def down():
    failures=[]
    for name in NAMES:
        try: docker('rm','-f','-v',name)
        except RuntimeError as exc:
            if 'No such container' not in str(exc):failures.append(name)
    if failures:
        raise RuntimeError('Could not stop disposable services: '+', '.join(failures)+'. Configuration was preserved for retry.')
    # Only files created by these disposable test tools; never arbitrary directories.
    for filename in ['env.json','s3.json','image.env','image-public.pem',*(name+'.env' for name in NAMES)]:
        (STATE/filename).unlink(missing_ok=True)


if __name__=='__main__':
    {'up':up,'down':down}[sys.argv[1]]();print('Local cluster services: '+sys.argv[1])
