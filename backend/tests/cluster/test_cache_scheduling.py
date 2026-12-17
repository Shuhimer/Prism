"""Isolated real-PG integration; no worker ports or shared test records are used."""
import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
import pytest
from fastapi import HTTPException
from app.cluster import db,repository,cache,scheduling
from app.cluster.context import scope,Attempt


from ..support.cluster_database import database


def seed_dataset(workspace='team',identifier='data'):
    with db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status) VALUES (%s,%s,'alice','demo','{}','origin','succeeded')",('origin-'+workspace,workspace))
        conn.execute("INSERT INTO prism_datasets(workspace,id,name,definition,profile,published,actor,origin_job,fence) VALUES (%s,%s,'test',%s,%s,TRUE,'alice',%s,1)",(workspace,identifier,Jsonb({'kind':'file','object':{'key':'immutable.parquet','etag':'v1','size':10}}),Jsonb({'rows':1,'columns':[]}), 'origin-'+workspace))


def payload(title='first',shared_scope=None):
    value={'identifier':'data','spec':{'kind':'bar','x':'group','y':'value','title':title}}
    if shared_scope: value['shared_scope']=shared_scope
    return value


def finish(job,result=None):
    row=repository.claim(job['id']);assert row
    with scope(row['actor'],row['workspace'],Attempt(job['id'],row['attempt'],'unused')):
        repository.finish(job['id'],row['attempt'],result=result or {'value':{'data':[{'label':'a','value':10}]}})


def test_singleflight_cache_cancellation_and_idempotency(database):
    seed_dataset()
    def submit(index):
        with scope('alice','team'): return repository.submit('chart',payload(str(index)),key='request-'+str(index))
    with ThreadPoolExecutor(max_workers=6) as pool: jobs=list(pool.map(submit,range(6)))
    assert len({job['id'] for job in jobs})==1
    job=jobs[0]
    with scope('alice','team'):
        with pytest.raises(HTTPException) as denied: repository.cancel(job['id'])
        assert denied.value.status_code==409
        assert repository.get(job['id'])['status']=='queued'
        finish(job)
        assert repository.submit('chart',payload('changed presentation'))['id']==job['id']
        assert repository.submit('chart',payload('2'),key='request-2')['id']==job['id']
        with pytest.raises(HTTPException) as conflict: repository.submit('chart',payload('different'),key='request-2')
        assert conflict.value.status_code==409
        assert repository.get(job['id'])['attempt']==1
    with db.connection() as conn:
        assert conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE kind='chart'").fetchone()['n']==1
        conn.execute("UPDATE prism_query_cache SET expires_at=now()-interval '1 second'")
    with scope('alice','team'):
        new=repository.submit('chart',payload())
        assert new['id']!=job['id']
        assert repository.cancel(new['id'])['status']=='cancelled'


def test_cache_scopes_normalization_and_result_bound(database,monkeypatch):
    seed_dataset('team');seed_dataset('other')
    with scope('alice','team'):
        first=repository.submit('chart',payload(shared_scope='grant1:widget:1'))
        assert repository.submit('chart',payload(shared_scope='grant2:widget:1'))['id']!=first['id']
        monkeypatch.setenv('PRISM_QUERY_CACHE_RESULT_BYTES','5')
        finish(first)
        assert repository.submit('chart',payload(shared_scope='grant1:widget:1'))['id']!=first['id']
    with scope('alice','other'):
        assert repository.submit('chart',payload(shared_scope='grant1:widget:1'))['id']!=first['id']
    filters=[{'column':'x','operator':'in','values':['b',None,'a','a']},{'column':'n','operator':'range','lower':0}]
    assert cache.canonical_filters(filters)==cache.canonical_filters(list(reversed(filters[:-1]+[filters[-1]])))
    with scope('alice','team'),db.connection() as conn:
        one={'identifier':'data','spec':{'filters':filters}}
        two={'identifier':'data','spec':{'filters':[{**filters[0],'values':['a','b',None]},filters[1]]}}
        assert cache.fingerprint(conn,'query',one)==cache.fingerprint(conn,'query',two)
        conn.execute("UPDATE prism_datasets SET definition=definition || %s WHERE workspace='team' AND id='data'",(Jsonb({'snapshot':'new'}),))
        changed=cache.fingerprint(conn,'query',one)
    # Dataset ID and immutable definition both contribute; same ID cannot silently
    # reuse a cached result if a migration replaces its snapshot.
    with scope('alice','team'),db.connection() as conn:
        conn.execute("UPDATE prism_datasets SET definition=definition - 'snapshot' WHERE workspace='team' AND id='data'")
        assert cache.fingerprint(conn,'query',one)!=changed


def test_request_trace_survives_dispatch_and_worker_retry(database, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.bootstrap.application import create_app
    from app.cluster import auth, dispatcher, operations
    from app.infrastructure import tracing

    events = []
    delivered = []
    calls = []

    def run(kind, payload):
        calls.append(tracing.current_trace())
        if len(calls) == 1:
            raise RuntimeError('retry a transient failure')
        return {'value': 'done'}

    monkeypatch.delenv('PRISM_LOG_FORMAT', raising=False)
    monkeypatch.setenv('DATA_VIZ_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('PRISM_MAX_ATTEMPTS', '3')
    monkeypatch.setattr(tracing._log, 'info', lambda _, line: events.append(json.loads(line)))
    monkeypatch.setattr(auth, 'verify_memberships', lambda _: ('alice', 'team', ['team']))
    monkeypatch.setattr(operations, 'execute', run)
    monkeypatch.setattr(dispatcher.app, 'send_task', lambda name, *, args, **_: delivered.append((name, args)))

    app = create_app()
    client = TestClient(app)
    response = client.post('/api/demo', headers={'Idempotency-Key': 'trace-retry'})
    assert response.status_code == 202
    job_id = response.json()['id']
    request_id = response.headers['X-Request-ID']
    duplicate = client.post('/api/demo', headers={'Idempotency-Key': 'trace-retry'})
    assert duplicate.json()['id'] == job_id
    assert duplicate.headers['X-Request-ID'] != request_id

    for attempt in (1, 2):
        assert dispatcher.dispatch_once() == 1
        task, args = delivered.pop()
        dispatcher.app.tasks[task](*args)
        assert tracing.current_trace() == tracing.RequestTrace()
        with db.connection() as conn:
            row = conn.execute('SELECT * FROM prism_jobs WHERE id=%s', (job_id,)).fetchone()
            assert (row['attempt'], row['status']) == (attempt, 'queued' if attempt == 1 else 'succeeded')
            assert row['request_id'] == request_id
            assert row['payload'] == {}
            conn.execute('UPDATE prism_jobs SET available_at=now() WHERE id=%s', (job_id,))
            conn.execute('UPDATE prism_outbox SET available_at=now() WHERE job_id=%s', (job_id,))

    trace = tracing.RequestTrace(request_id, '/api/demo')
    assert calls == [trace, trace]
    traced = [event for event in events if event['request_id'] == request_id and event['job_id'] == job_id]
    assert all(event['route'] == trace.route and event['duration_ms'] >= 0 for event in traced)
    assert [(event['event'], event['attempt'], event['outcome']) for event in traced] == [
        ('job.submit', 0, 'queued'),
        ('job.dispatch', 1, 'published'),
        ('job.attempt', 1, 'retrying'),
        ('job.dispatch', 2, 'published'),
        ('job.attempt', 2, 'succeeded'),
    ]


def seed_job(conn,workspace,kind='demo'):
    identifier=uuid4().hex
    conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash) VALUES (%s,%s,'alice',%s,'{}','test')",(identifier,workspace,kind))
    conn.execute('INSERT INTO prism_outbox(job_id,queue) VALUES (%s,%s)',(identifier,'prism.'+scheduling.lane(kind)))
    return identifier


def test_dispatch_wakes_both_replicas_after_commit_and_on_capacity_release(database):
    from app.cluster import dispatcher

    with db.connection() as conn:
        scheduling.migrate_dispatch_wakeup(conn)

    def assert_wakeup():
        for listener in listeners:
            notifications=list(listener.notifies(timeout=1,stop_after=1))
            assert [(item.channel,item.payload) for item in notifications]==[('prism_dispatch','')]

    def assert_quiet():
        for listener in listeners:
            assert list(listener.notifies(timeout=.02,stop_after=1))==[]

    with dispatcher.listen_for_dispatch() as first,dispatcher.listen_for_dispatch() as second:
        listeners=(first,second)
        with scope('alice','team'),db.connection() as conn:
            repository.submit('demo',{},conn=conn)
            assert_quiet()
            raise psycopg.Rollback()
        assert_quiet()
        with scope('alice','team'):
            active=repository.submit('demo',{})
            waiting=repository.submit('demo',{})
        # Each committed admission wakes each replica. Drain the coalesced pair.
        for listener in listeners:
            notifications=list(listener.notifies(timeout=1,stop_after=2))
            assert [(item.channel,item.payload) for item in notifications]==[('prism_dispatch','')]*2
        row=repository.claim(active['id'])
        assert row and repository.heartbeat(active['id'],row['attempt'])
        with db.connection() as conn:
            assert scheduling.dispatch_rows(conn)==[]
        assert_quiet()
        with scope('alice','team',Attempt(active['id'],row['attempt'],'unused')):
            repository.finish(active['id'],row['attempt'],result={})
        assert_wakeup()
        with db.connection() as conn:
            assert [candidate['job_id'] for candidate in scheduling.dispatch_rows(conn)]==[waiting['id']]


def test_fair_claim_defers_without_consuming_attempts(database):
    with db.connection() as conn:
        a1=seed_job(conn,'abusive');a2=seed_job(conn,'abusive');b=seed_job(conn,'other')
        assert scheduling.claim(conn,a1,90)['attempt']==1
        assert scheduling.claim(conn,a2,90) is None
        assert scheduling.claim(conn,b,90)['attempt']==1
        deferred=conn.execute('SELECT * FROM prism_jobs WHERE id=%s',(a2,)).fetchone()
        assert deferred['status']=='queued' and deferred['attempt']==0
        assert conn.execute('SELECT 1 FROM prism_outbox WHERE job_id=%s AND delivered_at IS NULL',(a2,)).fetchone()
        conn.execute("UPDATE prism_jobs SET status='succeeded',lease_until=NULL WHERE id=%s",(a1,))
        conn.execute('UPDATE prism_jobs SET available_at=now() WHERE id=%s',(a2,))
        assert scheduling.claim(conn,a2,90)['attempt']==1


@pytest.mark.parametrize('broker_fails',[False,True])
def test_worker_defer_survives_the_original_publish_result(database,monkeypatch,broker_fails):
    from app.cluster import dispatcher

    with db.connection() as conn:
        active=seed_job(conn,'team')
        waiting=seed_job(conn,'team')
        # An older delivery can be claimed after this scan has reserved a slot.
        conn.execute('UPDATE prism_outbox SET delivered_at=now() WHERE job_id=%s',(active,))
        original=conn.execute('SELECT id FROM prism_outbox WHERE job_id=%s',(waiting,)).fetchone()['id']

    def publish(*args,**kwargs):
        assert kwargs['args']==[waiting]
        with db.connection() as conn:
            assert scheduling.claim(conn,active,90)
            assert scheduling.claim(conn,waiting,90) is None
            retry=conn.execute('SELECT id,available_at>now() AS delayed FROM prism_outbox WHERE job_id=%s AND delivered_at IS NULL',(waiting,)).fetchone()
            assert retry and retry['id']!=original and retry['delayed']
            conn.execute("UPDATE prism_jobs SET status='succeeded',lease_until=NULL WHERE id=%s",(active,))
            conn.execute('UPDATE prism_jobs SET available_at=now() WHERE id=%s',(waiting,))
            conn.execute('UPDATE prism_outbox SET available_at=now() WHERE id=%s',(retry['id'],))
            assert [candidate['outbox_id'] for candidate in scheduling.dispatch_rows(conn)]==[retry['id']]
        if broker_fails: raise OSError('confirmation lost after the broker accepted delivery')

    monkeypatch.setattr(dispatcher.app,'send_task',publish)
    assert dispatcher.dispatch_once()==1
    with db.connection() as conn:
        assert conn.execute('SELECT 1 FROM prism_dispatch_reservations WHERE job_id=%s',(waiting,)).fetchone()
        assert conn.execute('SELECT count(*) AS n FROM prism_outbox WHERE job_id=%s AND delivered_at IS NULL',(waiting,)).fetchone()['n']==1
        assert scheduling.claim(conn,waiting,90)['attempt']==1


def test_dispatch_reservations_round_robin_and_retry(database):
    with db.connection() as conn:
        a=[seed_job(conn,'abusive') for _ in range(20)];b=seed_job(conn,'other')
        rows=scheduling.dispatch_rows(conn,limit=1)
        assert len(rows)==1 and rows[0]['workspace']=='abusive'
        conn.execute('UPDATE prism_outbox SET delivered_at=now() WHERE id=%s',(rows[0]['outbox_id'],))
        next_rows=scheduling.dispatch_rows(conn,limit=20)
        assert [row['job_id'] for row in next_rows]==[b]
        # Lost/unclaimed dispatch reservations expire and become eligible again.
        conn.execute("UPDATE prism_dispatch_reservations SET expires_at=now()-interval '1 second'")
        rows=scheduling.dispatch_rows(conn,limit=20)
        assert {row['workspace'] for row in rows}=={'abusive','other'}


def test_slot_freed_during_scan_does_not_reorder_same_lane(database):
    with db.connection() as conn:
        active=seed_job(conn,'team')
        earlier=seed_job(conn,'team')
        later=seed_job(conn,'team')
        conn.execute("UPDATE prism_jobs SET actor='bob' WHERE id=%s",(later,))
        other=seed_job(conn,'other')
        assert scheduling.claim(conn,active,90)

    def finish():
        with db.connection() as conn:
            conn.execute("UPDATE prism_jobs SET status='succeeded',lease_until=NULL WHERE id=%s",(active,))

    with ThreadPoolExecutor(max_workers=1) as worker,db.connection() as conn:
        class ObservedConnection:
            cursor=conn.cursor

            def execute(self,query,params=()):
                result=conn.execute(query,params)
                if query.startswith('SELECT kind,actor,count(*)') and params==('team','batch'):
                    worker.submit(finish).result(timeout=5)
                return result

        assert [row['job_id'] for row in scheduling.dispatch_rows(ObservedConnection(),limit=1)]==[other]
    with db.connection() as conn:
        assert [row['job_id'] for row in scheduling.dispatch_rows(conn,limit=1)]==[earlier]


def test_cancellation_cannot_terminate_another_actor_job(database):
    with scope('alice','team'): job=repository.submit('demo',{})
    with scope('bob','team'):
        with pytest.raises(HTTPException) as denied: repository.cancel(job['id'])
        assert denied.value.status_code==403
    with scope('alice','team'): assert repository.cancel(job['id'])['status']=='cancelled'


def test_subscriber_waiting_for_finish_reuses_newly_committed_result(database):
    seed_dataset()
    with scope('alice','team'):
        job=repository.submit('chart',payload())
        assert repository.claim(job['id'])
    def subscribe():
        with scope('alice','team'): return repository.submit('chart',payload('new title'))
    with ThreadPoolExecutor(max_workers=1) as pool:
        with scope('alice','team'),db.connection() as conn:
            conn.execute('SELECT id FROM prism_jobs WHERE id=%s FOR UPDATE',(job['id'],))
            result={'value':{'data':[]}}
            conn.execute("UPDATE prism_jobs SET status='succeeded',result=%s WHERE id=%s",(Jsonb(result),job['id']))
            cache.complete(conn,job['id'],result)
            pending=pool.submit(subscribe)
            with pytest.raises(TimeoutError): pending.result(timeout=.1)
        assert pending.result(timeout=5)['id']==job['id']


def test_cached_read_does_not_wait_for_global_admission(database):
    seed_dataset()
    with scope('alice','team'):
        job=repository.submit('chart',payload())
        finish(job)
    def read():
        with scope('alice','team'):return repository.submit('chart',payload('different title'))
    with ThreadPoolExecutor(max_workers=1) as workers:
        with db.connection() as blocker:
            blocker.execute('SELECT pg_advisory_xact_lock(74213178)')
            result=workers.submit(read).result(timeout=3)
            assert result['id']==job['id']


def test_cache_miss_releases_job_lock_before_admission(database,monkeypatch):
    seed_dataset()
    with scope('alice','team'):
        job=repository.submit('chart',payload());finish(job)
    with db.connection() as conn:conn.execute("UPDATE prism_query_cache SET expires_at=now()-interval '1 second'")
    import threading
    read_reached=threading.Event()
    original=cache.reuse
    def observed(conn,key):
        value=original(conn,key)
        if value is None:read_reached.set()
        return value
    monkeypatch.setattr(cache,'reuse',observed)
    def read():
        with scope('alice','team'):return repository.submit('chart',payload())
    # While another transaction owns global admission, a miss must roll back
    # its speculative row lock, so cancellation/retention can still lock it.
    with ThreadPoolExecutor(max_workers=1) as workers:
        with db.connection() as blocker:
            blocker.execute('SELECT pg_advisory_xact_lock(74213178)')
            pending=workers.submit(read)
            assert read_reached.wait(3)
            blocker.execute("SET LOCAL lock_timeout='1s'")
            blocker.execute('SELECT id FROM prism_jobs WHERE id=%s FOR UPDATE',(job['id'],))
        assert pending.result(timeout=5)['id']!=job['id']


def test_global_admission_remains_atomic_across_workspaces(database,monkeypatch):
    monkeypatch.setenv('PRISM_GLOBAL_MAX_JOBS','2')
    def submit(index):
        with scope('alice',f'tenant-{index}'):
            try:return repository.submit('demo',{})['status']
            except HTTPException as error:return error.status_code
    with ThreadPoolExecutor(max_workers=8) as workers:results=list(workers.map(submit,range(8)))
    assert results.count('queued')==2 and results.count(429)==6


def test_weighted_claim_preserves_budget_and_does_not_charge_attempt(database,monkeypatch):
    monkeypatch.setenv('PRISM_WORKSPACE_RUNNING_BATCH','8')
    monkeypatch.setenv('PRISM_WORKSPACE_BATCH_UNITS','4')
    with db.connection() as conn:
        heavy=seed_job(conn,'team','join')
        next_job=seed_job(conn,'team','analysis')
        interactive=seed_job(conn,'team','chart')
        assert scheduling.claim(conn,heavy,90)
        assert scheduling.claim(conn,next_job,90) is None
        assert conn.execute('SELECT attempt FROM prism_jobs WHERE id=%s',(next_job,)).fetchone()['attempt']==0
        assert scheduling.claim(conn,interactive,90)
        conn.execute("UPDATE prism_jobs SET status='failed',lease_until=NULL WHERE id=%s",(heavy,))
        conn.execute('UPDATE prism_jobs SET available_at=now() WHERE id=%s',(next_job,))
        assert scheduling.claim(conn,next_job,90)


def test_dispatch_skips_saturated_actor_without_blocking_other_actor(database,monkeypatch):
    monkeypatch.setenv('PRISM_WORKSPACE_RUNNING_BATCH','4')
    monkeypatch.setenv('PRISM_ACTOR_RUNNING_PER_LANE','1')
    with db.connection() as conn:
        first=seed_job(conn,'team','analysis');second=seed_job(conn,'team','analysis');other=seed_job(conn,'team','analysis')
        conn.execute("UPDATE prism_jobs SET actor='bob' WHERE id=%s",(other,))
        assert scheduling.claim(conn,first,90)
        rows=scheduling.dispatch_rows(conn)
        assert [row['job_id'] for row in rows]==[other]
        assert scheduling.claim(conn,second,90) is None
        assert scheduling.claim(conn,other,90)


def test_actor_admission_rejection_does_not_create_job_or_outbox(database,monkeypatch):
    monkeypatch.setenv('PRISM_ACTOR_MAX_JOBS','1')
    with scope('alice','team'):
        first=repository.submit('demo',{},key='first')
        assert repository.submit('demo',{},key='first')['id']==first['id']
        with pytest.raises(HTTPException) as caught:repository.submit('demo',{},key='second')
        assert caught.value.status_code==429
    with scope('bob','team'):assert repository.submit('demo',{})['id']!=first['id']
    with db.connection() as conn:
        assert conn.execute('SELECT count(*) AS n FROM prism_jobs').fetchone()['n']==2
        assert conn.execute('SELECT count(*) AS n FROM prism_outbox').fetchone()['n']==2


def test_capacity_metrics_count_live_dispatch_reservations_without_identity_leaks(database,monkeypatch):
    from app import accounts
    from app.cluster.metrics import capacity_status
    monkeypatch.setattr(accounts,'require_admin',lambda:None)
    with db.connection() as conn:
        running=seed_job(conn,'visible-team','analysis')
        reserved=seed_job(conn,'visible-team','prepare')
        expired=seed_job(conn,'visible-team','join')
        private=seed_job(conn,'private-team','join')
        conn.execute("UPDATE prism_jobs SET status='running',actor='private-actor',lease_until=now()+interval '60 seconds' WHERE id IN (%s,%s)",(running,private))
        for job,ttl in [(reserved,60),(expired,-1)]:
            conn.execute("INSERT INTO prism_dispatch_reservations VALUES (%s,'visible-team','batch',now()+(%s*interval '1 second'))",(job,ttl))
    with scope('admin','visible-team'):
        value=capacity_status()
    assert value['reserved_units']=={'interactive':0,'batch':6}
    assert value['blocked_jobs']==0
    assert 'private-team' not in json.dumps(value) and 'private-actor' not in json.dumps(value)
    assert all(identifier not in json.dumps(value) for identifier in (running,reserved,expired,private))


def test_lowered_budget_parks_existing_heavy_job_but_does_not_block_cheaper_kind(database,monkeypatch):
    from app import accounts
    from app.cluster.metrics import capacity_status
    monkeypatch.setattr(accounts,'require_admin',lambda:None)
    monkeypatch.setenv('PRISM_WORKSPACE_RUNNING_BATCH','4')
    monkeypatch.setenv('PRISM_WORKSPACE_BATCH_UNITS','1')
    with db.connection() as conn:
        heavy=seed_job(conn,'team','join')
        cheap=seed_job(conn,'team','agent_prompts')
        dispatched=scheduling.dispatch_rows(conn)
        assert [row['job_id'] for row in dispatched]==[cheap]
        blocked=conn.execute('SELECT status,attempt,error FROM prism_jobs WHERE id=%s',(heavy,)).fetchone()
        assert blocked['status']=='queued' and blocked['attempt']==0
        assert 'credits' in blocked['error'] and 'cancel' in blocked['error']
    with scope('admin','team'):
        assert capacity_status()['blocked_jobs']==1
    with db.connection() as conn:
        conn.execute("UPDATE prism_jobs SET status='succeeded' WHERE id=%s",(cheap,))
        scheduling.release(conn,cheap)
    monkeypatch.setenv('PRISM_WORKSPACE_BATCH_UNITS','4')
    with db.connection() as conn:
        dispatched=scheduling.dispatch_rows(conn)
        assert [row['job_id'] for row in dispatched]==[heavy]
        claimed=scheduling.claim(conn,heavy,90)
        assert claimed['attempt']==1 and claimed['error'] is None
    with scope('admin','team'):
        assert capacity_status()['blocked_jobs']==0


def test_concurrent_claims_cannot_exceed_weighted_workspace_budget(database,monkeypatch):
    monkeypatch.setenv('PRISM_WORKSPACE_RUNNING_BATCH','8')
    monkeypatch.setenv('PRISM_WORKSPACE_BATCH_UNITS','8')
    monkeypatch.setenv('PRISM_ACTOR_RUNNING_PER_LANE','8')
    with db.connection() as conn:
        identifiers=[seed_job(conn,'team','join') for _ in range(8)]
    def claim(identifier):
        with db.connection() as conn:
            return scheduling.claim(conn,identifier,90)
    with ThreadPoolExecutor(max_workers=8) as executor:
        results=list(executor.map(claim,identifiers))
    assert sum(result is not None for result in results)==2
    with db.connection() as conn:
        rows=conn.execute('SELECT status,attempt FROM prism_jobs WHERE workspace=%s',('team',)).fetchall()
        assert sum(row['status']=='running' for row in rows)==2
        assert all(row['attempt']==(1 if row['status']=='running' else 0) for row in rows)
        pending=conn.execute('SELECT job_id FROM prism_outbox WHERE delivered_at IS NULL').fetchall()
        assert len(pending)==len({row['job_id'] for row in pending})==8
