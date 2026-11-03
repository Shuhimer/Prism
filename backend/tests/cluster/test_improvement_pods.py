"""New contracts use shared storage and current authorization across two API pods."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import time
from app.cluster import db


def wait(client,job):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        item=client.get('/api/jobs/'+job['id']).json()
        if item['status'] in {'succeeded','failed','cancelled'}:
            assert item['status']=='succeeded',item
            return item
        time.sleep(.1)
    raise AssertionError('job timeout')


def test_semantics_compare_and_job_context_across_pods(cluster):
    workspace='improvements-'+uuid4().hex
    with cluster['client'](workspace) as a, cluster['client'](workspace,18081) as b, cluster['client']('other-'+workspace) as other:
        uploaded=a.post('/api/datasets',files={'file':('facts.csv','x,y\n'+''.join(f'{i},{i*2+(i%3)}\n' for i in range(40)),'text/csv')})
        assert uploaded.status_code==202,uploaded.text
        dataset_id=wait(b,uploaded.json())['result']['dataset_id']
        path=f'/api/datasets/{dataset_id}/semantics'
        spec={'expected_version':dataset_id,'observation_unit':'independent','units':{'y':'USD'},'revision':0}
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses=list(pool.map(lambda client:client.put(path,json=spec),[a,b]))
        assert sorted(v.status_code for v in responses)==[200,409]
        assert b.get(path).json()['revision']==1
        assert other.get(path).status_code in {403,404}
        request={'method':'regression_compare','features':['x'],'target':'y','observation_unit':'independent'}
        submitted=a.post(f'/api/datasets/{dataset_id}/analysis?background=true',json=request)
        assert submitted.status_code==202,submitted.text
        result=wait(b,submitted.json());run=result['id']
        assert len(result['result']['analysis']['tables'][0]['rows'])==3
        assert b.get(f'/api/jobs/{run}/context').json()['inputs'][0]['id']==dataset_id
        assert other.get(f'/api/jobs/{run}/context').status_code in {403,404}
        assert other.get(f'/api/analysis-runs/compare/pair?left={run}&right={run}').status_code in {403,404}


def test_saved_explanation_shared_projection_and_revocation(cluster):
    from psycopg.types.json import Jsonb
    workspace='saved-ai-'+uuid4().hex; recipient='recipient-'+uuid4().hex
    with cluster['client'](workspace) as owner, cluster['client'](recipient,18081) as guest:
        dataset_id=wait(owner,owner.post('/api/datasets',files={'file':('facts.csv',b'x,y\n1,2\n3,4\n','text/csv')}).json())['result']['dataset_id']
        run,board_id,widget_id=uuid4().hex,uuid4().hex,uuid4().hex
        value={'text':'Recorded explanation','scope':{'dataset_id':dataset_id,'columns':['x'],'prompt':'describe','filters':[]},'metadata':{'dataset_id':dataset_id,'physical_version_id':dataset_id,'rows':2,'columns':[{'name':'x','mean':2}]},'basis':{'evidence_status':'recorded','mode':'fixed_ai','input_token':'public-digest'},'model_id':'internal-model','model':'test','generated_at':'2026-11-03T00:00:00Z'}
        with db.connection() as conn:
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,result) VALUES (%s,%s,'user','agent_insight',%s,'test','succeeded',%s)",(run,workspace,Jsonb({'identifier':dataset_id}),Jsonb({'value':value})))
        widget={'id':widget_id,'kind':'agent','datasetId':dataset_id,'agentColumns':['x'],'agentPrompt':'describe','insightRunId':run,'config':{'title':'Saved'},'placed':True}
        path='/api/dashboards/'+board_id
        response=owner.put(path,json={'name':'Saved explanations','widgets':[widget]});assert response.status_code==200,response.text
        invited=owner.put(path+'/guests',json={'workspace':recipient,'subject':'user'});assert invited.status_code==200,invited.text
        grant=invited.json()['guests'][0]['id']
        route=f'/api/shared-dashboards/{grant}/widgets/{widget_id}/saved-insight'
        response=guest.get(route);assert response.status_code==200,response.text
        assert response.json()['text']=='Recorded explanation'
        assert dataset_id not in response.text and run not in response.text and 'internal-model' not in response.text
        assert guest.get('/api/agent-insights/'+run).status_code==404
        # Editing the board to remove the widget revokes its saved endpoint immediately.
        response=owner.put(path,json={'name':'Saved explanations','widgets':[],'revision':1});assert response.status_code==200,response.text
        assert guest.get(route).status_code==404
