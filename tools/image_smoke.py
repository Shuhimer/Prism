"""Run the built image as separate, read-only API / worker / dispatcher containers."""
import argparse,json,os,sys,time
from pathlib import Path
from uuid import uuid4
import httpx,jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cluster_infra import docker,ROOT,STATE


def main(image):
    import shutil
    receipt=STATE/'image-smoke.json'
    receipt.unlink(missing_ok=True)
    info=json.loads(docker('info','--format','{{json .}}'))
    driver=info['Driver']
    docker_root=Path(info['DockerRootDir'])
    # vfs duplicates image contents; overlay/snapshot drivers share immutable layers.
    required_gib=8 if driver=='vfs' else 2
    try:
        free=shutil.disk_usage(docker_root).free
    except FileNotFoundError:
        free=shutil.disk_usage(ROOT).free
    except PermissionError:
        raise RuntimeError(
            f'Cannot verify Docker storage at {docker_root}. '
            f'Check access and allow at least {required_gib} GiB free for Docker {driver}. '
            f'Workspace free space is {shutil.disk_usage(ROOT).free/1024**3:.1f} GiB.'
        ) from None
    if free<required_gib*1024**3:
        raise RuntimeError(f'Image smoke requires {required_gib} GiB free disk for Docker {driver}; {free/1024**3:.1f} GiB available. Remove unused build cache first.')
    # Resolve once so a retag cannot switch images between the migration and workers.
    identifier=docker('image','inspect','--format','{{.Id}}',image)
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    public=STATE/'image-public.pem';public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo));public.chmod(0o644)
    config=json.loads((STATE/'env.json').read_text())
    assert len(config.get('PRISM_MODEL_SIGNING_KEY','').encode())>=32, 'cluster signing Secret is required'
    config.update(PRISM_JWT_PUBLIC_KEY_FILE='/run/prism-public.pem',DATA_VIZ_DATA_DIR='/scratch/data',TMPDIR='/scratch',PRISM_STATIC_DIR='/app/frontend/dist')
    envfile=STATE/'image.env';envfile.write_text('\n'.join(f'{k}={v}' for k,v in config.items())+'\n');envfile.chmod(0o600)
    names=[]
    common=['--network=host','--read-only','--tmpfs','/scratch:rw,size=1073741824,uid=10001,gid=10001','--tmpfs','/tmp:rw,size=67108864,uid=10001,gid=10001','--env-file',str(envfile),'--mount','type=bind,src='+str(public)+',dst=/run/prism-public.pem,readonly']
    token=jwt.encode({'sub':'image-user','workspace':'image-'+uuid4().hex,'iss':config['PRISM_JWT_ISSUER'],'aud':config['PRISM_JWT_AUDIENCE'],'exp':int(time.time())+300},key,algorithm='RS256')
    try:
        docker('run','--rm',*common,identifier,'python','-m','app.cluster.db')
        for role,command in [('api',['python','-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18082']),('worker',['celery','-A','app.cluster.queue:app','worker','--concurrency=1','--queues=prism.interactive,prism.batch','--loglevel=WARNING','--without-gossip','--without-mingle']),('dispatcher',['python','-m','app.cluster.dispatcher'])]:
            name='prism-image-'+role;names.append(name)
            docker('run','-d','--name',name,*common,identifier,*command)
        with httpx.Client(base_url='http://127.0.0.1:18082',headers={'Authorization':'Bearer '+token},trust_env=False,timeout=10) as client:
            for _ in range(120):
                try:
                    if client.get('/api/ready').status_code==200: break
                except httpx.HTTPError: pass
                time.sleep(.25)
            else: raise RuntimeError('API image not ready')
            def wait(response):
                assert response.status_code==202
                identifier=response.json()['id']
                for _ in range(300):
                    job=client.get('/api/jobs/'+identifier).json()
                    if job['status']=='failed': raise RuntimeError('Image job failed')
                    if job['status']=='succeeded': return job['result']
                    time.sleep(.2)
                raise RuntimeError('Image job timeout')
            dataset=wait(client.post('/api/demo'))['dataset_id']
            assert client.get('/api/datasets/'+dataset).json()['rows']==240
            chart=wait(client.post(f'/api/datasets/{dataset}/chart',json={'kind':'bar','x':'category','y':'revenue'}))['value']
            assert chart['source_rows']==240
            run=wait(client.post(f'/api/datasets/{dataset}/analysis',json={'method':'kmeans','features':['revenue','cost'],'clusters':3,'persist_model':True}))['analysis']
            assert client.get('/api/models/'+run['model_id']).status_code==200
            predicted=wait(client.post('/api/models/'+run['model_id']+'/predict',json={'dataset_id':dataset}))['dataset_id']
            assert client.get('/api/datasets/'+predicted).json()['rows']==240
            wide_csv=(','.join(f'c{i}' for i in range(1001))+'\n'+','.join(str(i) for i in range(1001))+'\n').encode()
            wide_id=wait(client.post('/api/datasets',files={'file':('wide.csv',wide_csv)}))['dataset_id']
            wide=client.get('/api/datasets/'+wide_id).json()
            assert len(wide['columns'])==1001 and len(wide['preview'][0])==100
            window=wait(client.post('/api/datasets/'+wide_id+'/query',json={'columns':['c1000'],'limit':1}))['value']
            assert window['rows']==[{'c1000':1000}]
            assert client.get('/').status_code==200
        docker('exec','prism-image-worker','python','-c',"from app.cluster.queue import marker; assert marker().exists()")
        docker('exec','prism-image-api','python','-m','pip','check')
        labels=json.loads(docker('image','inspect','--format','{{json .Config.Labels}}',identifier)) or {}
        revision=labels.get('org.opencontainers.image.revision')
        if os.environ.get('GITHUB_SHA') and revision!=os.environ['GITHUB_SHA']:
            raise RuntimeError('Runtime image revision does not match this workflow commit')
        result={'commit':revision,'image':image,'image_id':identifier,'nonroot_readonly_api_worker_dispatcher':'passed','demo_rows':240,'chart_source_rows':240,'signed_model_and_inference_rows':240,'wide_ingest_columns':1001}
        receipt.write_text(json.dumps(result,indent=2)+'\n')
        print('Image smoke passed: non-root read-only API / worker / dispatcher, PostgreSQL, RabbitMQ, S3, async chart, signed model, inference and 1001-column ingest.')
    finally:
        for name in names:
            try:
                log=docker('logs',name);path=STATE/(name+'.log');path.write_text(log);path.chmod(0o600)
                docker('rm','-f',name)
            except RuntimeError: pass


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--image',default='prism-cluster:0.4.0');args=parser.parse_args();main(args.image)
