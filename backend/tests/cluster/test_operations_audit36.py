"""Real JWT cross-pod jobs, workspace status and restricted activity history."""
from uuid import uuid4
from app.cluster import db
from ..support.cluster_jobs import wait

def test_job_context_operations_activity_isolate_workspaces_and_roles(cluster):
    workspace='operations-'+uuid4().hex
    with cluster['client'](workspace) as owner,cluster['client'](workspace,18081) as second,cluster['client']('other-'+workspace) as outsider,cluster['client'](workspace) as member:
        member.headers['Authorization']='Bearer '+cluster['token'](workspace,'restricted')
        assert owner.get('/api/me').status_code==200 and member.get('/api/me').status_code==200
        with db.connection() as conn:
            conn.execute("UPDATE prism_accounts SET role='admin' WHERE workspace=%s AND subject='user'",(workspace,))
        assert member.get('/api/me').json()['role']=='member'
        uploaded=owner.post('/api/datasets',files={'file':('operations.csv','x\n'+''.join(f'{i}\n' for i in range(20)),'text/csv')});assert uploaded.status_code==202,uploaded.text
        task=wait(second,uploaded.json());dataset=task['result']['dataset_id']
        submitted=owner.post(f'/api/datasets/{dataset}/analysis?background=true',json={'method':'descriptive','features':['x']});assert submitted.status_code==202,submitted.text
        completed=wait(second,submitted.json());identifier=completed['id']
        assert second.get(f'/api/jobs/{identifier}/context').json()['inputs'][0]['id']==dataset
        assert outsider.get(f'/api/jobs/{identifier}').status_code in {403,404}
        assert outsider.get(f'/api/jobs/{identifier}/context').status_code in {403,404}
        assert outsider.post(f'/api/jobs/{identifier}/cancel').status_code in {403,404}
        assert identifier not in outsider.get('/api/jobs').text
        status=second.get('/api/operations');assert status.status_code==200 and status.json()['jobs'].get('succeeded',0)>=2
        outside=outsider.get('/api/operations');assert outside.status_code==200 and outside.json()['jobs']=={}
        member_status=member.get('/api/operations');assert member_status.status_code==200
        assert member_status.json()['jobs']==status.json()['jobs']
        for value in (status.json(),outside.json(),member_status.json()):
            assert not {'disk_free_bytes','disk_used_ratio','source_scheduler_stale'} & value.keys()
        assert member.get('/api/operations/capacity').status_code==403
        assert second.get('/api/operations/capacity').status_code==200
        assert member.get('/api/admin/activity').status_code==403
        history=second.get('/api/admin/activity');assert history.status_code==200
        assert dataset not in history.text and identifier not in history.text
        assert second.get('/api/admin/activity?subject=no-such-subject').json()['events']==[]
        assert second.get('/api/admin/activity?offset=-1').status_code==422
