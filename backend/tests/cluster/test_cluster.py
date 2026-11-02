import time
from uuid import uuid4
import pytest


def wait(client,response,timeout=90):
    assert response.status_code==202,response.text
    initial=response.json();deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        response=client.get('/api/jobs/'+initial['id']);assert response.status_code==200,response.text
        job=response.json()
        if job['status']=='failed': pytest.fail(str(job))
        if job['status']=='succeeded': return job
        time.sleep(.2)
    pytest.fail('Job timed out: '+str(job))


def test_shared_data_queries_and_workspace_isolation(cluster):
    workspace=uuid4().hex
    with cluster['client'](workspace) as a,cluster['client'](workspace,18081) as b,cluster['client']('other-'+workspace) as other:
        upload=a.post('/api/datasets',files={'file':('sales.csv',b'group,metric,value\na,x,10\na,y,20\nb,x,30\nb,y,40\n')},headers={'Idempotency-Key':'upload-1'})
        job=wait(b,upload);identifier=job['result']['dataset_id']
        data=b.get('/api/datasets/'+identifier).json();assert data['rows']==4
        assert data['engine']=='polars'
        assert len(b.get('/api/datasets').json())==1
        assert other.get('/api/datasets/'+identifier).status_code==404
        assert other.get('/api/jobs/'+job['id']).status_code==404
        assert other.get('/api/datasets').json()==[]
        assert a.post('/api/datasets',files={'file':('sales.csv',b'group,metric,value\na,x,10\na,y,20\nb,x,30\nb,y,40\n')},headers={'Idempotency-Key':'upload-1'}).json()['id']==job['id']
        chart=wait(a,b.post(f'/api/datasets/{identifier}/chart',json={'kind':'bar','x':'group','y':'value','aggregation':'sum'}))['result']['value']
        assert chart['source_rows']==4
        filtered=wait(b,a.post(f'/api/datasets/{identifier}/query',json={'filters':[{'column':'group','operator':'in','values':['a']}]}))['result']['value']
        assert filtered['returned_rows']==2
        pivot=wait(b,a.post(f'/api/datasets/{identifier}/pivot',json={'name':'Pivot','rows':['group'],'column':'metric','value':'value','aggregation':'sum'}))['result']['dataset_id']
        assert b.get('/api/datasets/'+pivot).json()['rows']==2
        join=wait(a,b.post('/api/datasets/join',json={'name':'Joined','left_id':identifier,'right_id':pivot,'keys':[{'left':'group','right':'group'}]}))['result']['dataset_id']
        assert a.get('/api/datasets/'+join).json()['rows']==4
        analysis=wait(a,b.post(f'/api/datasets/{identifier}/analysis',json={'method':'descriptive','features':['value']}))['result']['analysis']
        assert analysis['used_rows']==4
        export=wait(b,a.get(f'/api/datasets/{identifier}/export?format=parquet'))
        redirect=b.get(export['result']['download_url']);assert redirect.status_code==303
        import httpx
        with httpx.Client(trust_env=False) as downloader:
            file=downloader.get(redirect.headers['location']);assert file.status_code==200;assert file.content[:4]==b'PAR1'
        assert other.get(export['result']['download_url']).status_code==404
        definition=b.get(f'/api/datasets/{identifier}/definition').json();assert 'object' not in definition
        # Each API and worker uses its own filesystem; only PG + S3 are shared.
        assert (cluster['directory']/'api1'/'workspace.sqlite3').exists() is False
        assert (cluster['directory']/'api2'/'workspace.sqlite3').exists() is False


def test_dashboard_revision_and_authentication(cluster):
    workspace=uuid4().hex
    with cluster['client'](workspace) as a,cluster['client'](workspace,18081) as b,cluster['client']('other-'+workspace) as other:
        board=a.get('/api/dashboards').json()[0]
        response=b.put('/api/dashboards/'+board['id'],json={'name':'Shared board','widgets':[],'revision':board['revision']})
        assert response.status_code==200,response.text
        assert a.get('/api/dashboards').json()[0]['revision']==2
        assert a.put('/api/dashboards/'+board['id'],json={'name':'Stale','widgets':[],'revision':1}).status_code==409
        assert other.get('/api/dashboards').json()[0]['id']!=board['id']
        assert a.get('/api/datasets',headers={'Authorization':'Bearer invalid','X-Workspace':workspace}).status_code==401
        assert a.post('/api/demo',headers={'Origin':'https://evil.test'}).status_code==403
        assert a.get('/api/health',headers={'Authorization':''}).status_code==200
        first=a.post('/api/demo',headers={'Idempotency-Key':'demo'})
        assert a.post('/api/demo',headers={'Idempotency-Key':'demo'}).json()['id']==first.json()['id']
        wait(b,first)


def test_fencing_and_atomic_publication(cluster,monkeypatch):
    from app.cluster import repository,db
    from app.cluster.context import scope,Attempt
    workspace=uuid4().hex
    monkeypatch.setattr(repository,'queue',lambda _: 'prism.test-fencing')
    with scope('owner',workspace):
        # Claim before publishing. Dispatcher delivery can only produce a harmless duplicate.
        job=repository.submit('demo',{})
        row=repository.claim(job['id']);assert row
        identifier=uuid4().hex
        with scope('owner',workspace,Attempt(job['id'],row['attempt'],identifier)):
            repository.dataset_pending(identifier,'pending',{'kind':'file'})
            repository.dataset_profile(identifier,{'rows':1,'columns':[]})
        with pytest.raises(Exception) as missing: repository.dataset_row(identifier)
        assert missing.value.status_code==404
        with db.connection() as conn: conn.execute("UPDATE prism_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",(job['id'],))
        next_row=repository.claim(job['id']);assert next_row['attempt']==row['attempt']+1
        with scope('owner',workspace,Attempt(job['id'],row['attempt'],identifier)):
            with pytest.raises(repository.LostLease): repository.finish(job['id'],row['attempt'],result={})
            with pytest.raises(repository.LostLease): repository.dataset_discard(identifier)
        with scope('owner',workspace,Attempt(job['id'],next_row['attempt'],identifier)):
            repository.dataset_pending(identifier,'current',{'kind':'file'})
            repository.dataset_profile(identifier,{'rows':1,'columns':[]})
            repository.finish(job['id'],next_row['attempt'],result={'dataset_id':identifier})
        assert repository.dataset_row(identifier)['published']
        assert repository.claim(job['id']) is None


def test_worker_death_recovers_without_duplicate_dataset(cluster):
    for worker in cluster['workers']: cluster['kill'](worker)
    slow=cluster['worker']('slow-worker','30')
    workspace=uuid4().hex
    with cluster['client'](workspace) as a,cluster['client'](workspace,18081) as b:
        response=a.post('/api/demo');identifier=response.json()['id']
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            if b.get('/api/jobs/'+identifier).json()['status']=='running': break
            time.sleep(.2)
        else: pytest.fail('Slow worker never claimed the job')
        cluster['kill'](slow)
        cluster['workers'][:]=[cluster['worker']('replacement1',queues='prism.interactive'),cluster['worker']('replacement2',queues='prism.batch')]
        job=wait(b,response)
        assert job['attempt']>=2
        assert len(a.get('/api/datasets').json())==1
        assert a.get('/api/datasets/'+job['result']['dataset_id']).status_code==200


def test_broker_outage_keeps_accepted_job(cluster):
    workspace=uuid4().hex;infra=cluster['infra']
    infra.docker('stop','prism-test-rabbit')
    try:
        with cluster['client'](workspace) as a:
            response=a.post('/api/demo');assert response.status_code==202
            time.sleep(2)
            assert a.get('/api/jobs/'+response.json()['id']).json()['status']=='queued'
    finally: infra.docker('start','prism-test-rabbit')
    with cluster['client'](workspace,18081) as b: assert wait(b,response,120)['status']=='succeeded'


def test_concurrent_admission_limit_is_atomic(cluster,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.cluster import repository,db
    from app.cluster.context import scope
    from fastapi import HTTPException
    workspace=uuid4().hex
    monkeypatch.setenv('PRISM_WORKSPACE_MAX_JOBS','2')
    monkeypatch.setattr(repository,'queue',lambda _: 'prism.test-admission')
    def submit(_):
        with scope('owner',workspace):
            try: return repository.submit('demo',{})['status']
            except HTTPException as exc: return exc.status_code
    with ThreadPoolExecutor(max_workers=8) as executor: results=list(executor.map(submit,range(8)))
    assert results.count('queued')==2
    assert results.count(429)==6
    with db.connection() as conn: conn.execute("UPDATE prism_jobs SET status='failed',error='integration test cleanup' WHERE workspace=%s",(workspace,))


def test_s3_cache_pin_budget_and_workspace_scope(cluster,monkeypatch,tmp_path):
    from app.cluster import blobs
    from app.cluster.context import scope
    from fastapi import HTTPException
    monkeypatch.setenv('DATA_VIZ_DATA_DIR',str(tmp_path/'cache-root'))
    monkeypatch.setenv('PRISM_CACHE_BYTES','15')
    source=tmp_path/'first.csv';source.write_bytes(b'abcdefghij')
    source2=tmp_path/'second.csv';source2.write_bytes(b'0123456789')
    workspace=uuid4().hex
    with scope('owner',workspace):
        first,second=blobs.put(source),blobs.put(source2)
        with blobs.cache_scope():
            pinned=blobs.local(first);assert pinned.read_bytes()==source.read_bytes()
            with pytest.raises(HTTPException) as full: blobs.local(second)
            assert full.value.status_code==507
            assert pinned.exists()
        with blobs.cache_scope():
            assert blobs.local(second).read_bytes()==source2.read_bytes()
            assert not pinned.exists()
    with scope('other','other-workspace'),blobs.cache_scope():
        with pytest.raises(HTTPException) as denied: blobs.local(first)
        assert denied.value.status_code==403


def test_cluster_browser(cluster):
    import os,subprocess
    from pathlib import Path
    if os.environ.get('PRISM_BROWSER_TESTS')!='1': pytest.skip('Optional Chromium UI checks')
    directory=Path('/workspace/artifacts') if Path('/workspace/artifacts').exists() else cluster['directory']
    workspace=uuid4().hex
    from app.cluster import blobs
    from app.cluster.context import scope
    with scope('browser',workspace):
        blobs.client().put_object(Bucket=blobs.bucket(),Key=blobs.prefix()+'inbox/facts.csv',Body=b'group,value\na,10\nb,20\n')
    result=subprocess.run(['python',str(Path(__file__).with_name('browser.py'))],env={**os.environ,'PRISM_TEST_TOKEN':cluster['token'](workspace),'PRISM_TEST_ARTIFACTS':str(directory)},text=True,capture_output=True,timeout=180)
    assert result.returncode==0,result.stdout+result.stderr
    print(result.stdout)
