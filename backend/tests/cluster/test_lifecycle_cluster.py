from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4
from app import activity,report_delivery
from app.cluster import db
from app.cluster.context import scope


def test_asset_recovery_policy_and_report_scheduling_across_pods(cluster):
    workspace='lifecycle-'+uuid4().hex
    with cluster['client'](workspace) as first,cluster['client'](workspace,18081) as second:
        first.get('/api/me')
        with db.connection() as conn:conn.execute("UPDATE prism_accounts SET role='admin' WHERE workspace=%s AND subject='user'",(workspace,))
        created=first.put('/api/dashboards/lifecycle',json={'name':'Version one','widgets':[]})
        assert created.status_code==200,created.text
        changed=second.put('/api/dashboards/lifecycle',json={'name':'Version two','widgets':[],'revision':1})
        assert changed.status_code==200,changed.text
        history=first.get('/api/assets/dashboard/lifecycle/history').json()
        assert len(history)==1
        restored=second.post('/api/assets/dashboard/lifecycle/history/'+history[0]['id']+'/restore',json={'revision':2})
        assert restored.status_code==200 and restored.json()['name']=='Version one'
        assert first.put('/api/dashboards/lifecycle/guests',json={'workspace':'guest-'+workspace,'subject':'user'}).status_code==200
        assert first.request('DELETE','/api/assets/dashboard/lifecycle',json={'revision':3}).status_code==200
        with cluster['client']('guest-'+workspace) as guest:assert guest.get('/api/shared-dashboards').json()==[]
        assert all(b['id']!='lifecycle' for b in second.get('/api/dashboards').json())
        assert second.post('/api/assets/dashboard/lifecycle/restore').status_code==200
        policy=first.get('/api/admin/log-policy').json()
        assert second.patch('/api/admin/log-policy',json={'activity_days':30,'audit_days':90,'revision':policy['revision']}).status_code==200
        schedule_id=uuid4().hex
        created=first.put('/api/report-schedules/'+schedule_id,json={'name':'Daily','board_id':'lifecycle','recipients':['test@example.invalid'],'enabled':True})
        assert created.status_code==200,created.text
        with db.connection() as conn:conn.execute('UPDATE prism_report_schedules SET next_due_at=%s WHERE id=%s',((activity.now()-timedelta(minutes=1)).isoformat(),schedule_id))
        # The test workspace has no SMTP configuration: dispatch cannot send mail.
        with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lambda _:report_delivery.tick(),range(2)))
        with db.connection() as conn:
            deliveries=conn.execute('SELECT id FROM prism_report_deliveries WHERE schedule_id=%s',(schedule_id,)).fetchall()
            assert len(deliveries)==1
        with scope('user',workspace):
            result=activity.collect(instant=activity.now()+timedelta(days=31))
            assert result['eligible']['prism_activity']>0
        other=cluster['client']('other-'+workspace)
        with other:
            assert other.get('/api/assets/dashboard/lifecycle/history').status_code==404
            assert other.get('/api/report-schedules').json()==[]
