from uuid import uuid4,NAMESPACE_URL,uuid5
import pytest
from app import accounts,storage
from app.cluster import db,repository,operations
from app.cluster.context import scope,Attempt

def test_accounts_cross_pod_permissions_and_suspended_jobs(cluster):
    workspace='accounts-'+uuid4().hex
    with cluster['client'](workspace) as admin,cluster['client'](workspace,18081) as member,cluster['client']('other-'+workspace) as other:
        member.headers['Authorization']='Bearer '+cluster['token'](workspace,'member')
        first=admin.get('/api/me');assert first.status_code==200,first.text
        # Seed only this isolated test workspace, as a deployment bootstrap would.
        with db.connection() as conn:conn.execute("UPDATE prism_accounts SET role='admin' WHERE workspace=%s AND subject='user'",(workspace,))
        assert admin.get('/api/me').json()['can_manage_accounts']
        assert member.get('/api/admin/accounts').status_code==403
        created=admin.post('/api/admin/accounts',json={'subject':'member','display_name':'구성원'})
        assert created.status_code==409  # First signed access already enrolled the account.
        assert admin.post('/api/admin/accounts',json={'subject':'future-user','display_name':'새 계정'}).status_code==201
        before=member.get('/api/me').json()
        changed=member.patch('/api/me',json={'display_name':'My profile','preferences':{'theme':'dark','timezone':'UTC','default_page':'data'},'revision':before['revision']})
        assert changed.status_code==200
        assert other.get('/api/admin/accounts').status_code==403
        revision=changed.json()['revision']
        actor='member'
        with scope(actor,workspace):job=repository.submit('demo',{})
        suspended=admin.patch('/api/admin/accounts/member',json={'role':'member','status':'suspended','revision':revision})
        assert suspended.status_code==200,suspended.text
        assert member.get('/api/me').status_code==403
        assert member.get('/api/datasets').status_code==403
        assert member.post('/api/demo').status_code==403
        with scope(actor,workspace):
            claimed=repository.claim(job['id'])
            if claimed:
                attempt=Attempt(job['id'],claimed['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+job['id']).hex)
                with scope(actor,workspace,attempt):
                    from fastapi import HTTPException
                    with pytest.raises(HTTPException):operations.execute('demo',{})
                    repository.finish(job['id'],claimed['attempt'],error='계정 이용 중지')
        audit=admin.get('/api/admin/audit').json()['events']
        assert any(e['target']=='member' and e['action']=='account.update' for e in audit)
        resumed=admin.patch('/api/admin/accounts/member',json={'role':'member','status':'active','revision':suspended.json()['revision']})
        assert resumed.status_code==200 and member.get('/api/me').status_code==200
        assert admin.patch('/api/admin/accounts/member',json={'role':'admin','status':'active','revision':revision}).status_code==409
        assert admin.patch('/api/admin/accounts/user',json={'role':'member','status':'active','revision':first.json()['revision']}).status_code==409
