"""Bounded functional concurrency sample, not a production SLA benchmark."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import statistics
import time
from uuid import uuid4


def await_job(client,response,timeout=45):
    assert response.status_code==202,response.text
    job=response.json();deadline=time.monotonic()+timeout
    while job['status'] not in {'succeeded','failed','cancelled'}:
        assert time.monotonic()<deadline,'load sample job timeout'
        time.sleep(.1)
        response=client.get('/api/jobs/'+job['id']);assert response.status_code==200,response.text
        job=response.json()
    assert job['status']=='succeeded',job.get('error')
    return job


def summary(samples):
    ordered=sorted(item['seconds'] for item in samples)
    return {'requests':len(samples),'successes':sum(item['success'] for item in samples),
            'success_rate':sum(item['success'] for item in samples)/len(samples),
            'p50_seconds':statistics.median(ordered),
            'p95_seconds':ordered[max(0,math.ceil(len(ordered)*.95)-1)],
            'max_seconds':max(ordered),
            'unique_jobs':len({item['job_id'] for item in samples if item['job_id']}),
            'errors':[item['error'] for item in samples if not item['success']]}


def test_release_concurrency_sample(cluster):
    datasets=[]
    content=('group,value\n'+''.join(f'g{i%10},{i}\n' for i in range(1000))).encode()
    for index in range(3):
        workspace='release-load-'+uuid4().hex
        with cluster['client'](workspace) as client:
            job=await_job(client,client.post('/api/datasets',files={'file':('load.csv',content)}))
            datasets.append((workspace,job['result']['dataset_id']))
    requests=[datasets[i%len(datasets)] for i in range(36)]
    def query(source):
        start=time.monotonic();job=None
        try:
            with cluster['client'](source[0]) as client:
                job=await_job(client,client.post('/api/datasets/'+source[1]+'/chart',json={'kind':'bar','x':'group','y':'value','aggregation':'sum'}))
                rows=job['result']['value']['data']
                assert sum(row['value'] for row in rows)==499500
            return {'seconds':time.monotonic()-start,'success':True,'job_id':job['id'],'error':None}
        except Exception as exc:
            return {'seconds':time.monotonic()-start,'success':False,'job_id':job['id'] if job else None,'error':str(exc)}
    with ThreadPoolExecutor(max_workers=12) as pool: cold=list(pool.map(query,requests))
    with ThreadPoolExecutor(max_workers=12) as pool: warm=list(pool.map(query,requests))
    report={'scope':'local functional concurrency sample; not production capacity or SLA',
            'workspaces':3,'rows_per_dataset':1000,'concurrency':12,'requests_per_phase':36,
            'poll_interval_seconds':.1,'cold':summary(cold),'warm':summary(warm)}
    report['warm_reused_cold_jobs']={item['job_id'] for item in warm if item['success']}<={item['job_id'] for item in cold if item['success']}
    destination=Path(os.environ.get('PRISM_LOAD_REPORT',str(Path(__file__).resolve().parents[3]/'.cluster-local/release-load.json')))
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(report,ensure_ascii=False))
    assert report['cold']['success_rate']==1,report
    assert report['warm']['success_rate']==1,report
    assert report['cold']['unique_jobs']==3,report
    assert report['warm_reused_cold_jobs'],report
