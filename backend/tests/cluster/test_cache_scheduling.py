"""Isolated real-PG integration; no worker ports or shared test records are used."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
import pytest
from fastapi import HTTPException
from app.cluster import db,repository,cache,scheduling
from app.cluster.context import scope,Attempt


@pytest.fixture
def database(monkeypatch):
    if os.environ.get('PRISM_RUN_CLUSTER_TESTS')!='1': pytest.skip('Requires local PostgreSQL infrastructure')
    config=json.loads((Path(__file__).resolve().parents[3]/'.cluster-local/env.json').read_text())
    base=config['PRISM_DATABASE_URL'];schema='cache_test_'+uuid4().hex
    with psycopg.connect(base,autocommit=True) as conn: conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    if db.pool.cache_info().currsize:
        db.pool().close()
    db.pool.cache_clear()
    for key,value in config.items(): monkeypatch.setenv(key,value)
    monkeypatch.setenv('PRISM_DATABASE_URL',make_conninfo(base,options='-csearch_path='+schema))
    db.pool.cache_clear()
    with db.connection() as conn:
        conn.execute(db.SCHEMA)
        conn.execute('ALTER TABLE prism_jobs DROP CONSTRAINT prism_jobs_status_check')
        conn.execute("ALTER TABLE prism_jobs ADD CONSTRAINT prism_jobs_status_check CHECK(status IN ('queued','running','succeeded','failed','cancelled'))")
        from app import accounts,activity,assets,report_delivery
        cache.migrate(conn);scheduling.migrate(conn);accounts.migrate(conn);activity.migrate(conn);assets.migrate(conn);report_delivery.migrate(conn)
    try: yield
    finally:
        db.pool().close();db.pool.cache_clear()
        with psycopg.connect(base,autocommit=True) as conn: conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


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


def seed_job(conn,workspace,kind='demo'):
    identifier=uuid4().hex
    conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash) VALUES (%s,%s,'alice',%s,'{}','test')",(identifier,workspace,kind))
    conn.execute('INSERT INTO prism_outbox(job_id,queue) VALUES (%s,%s)',(identifier,'prism.'+scheduling.lane(kind)))
    return identifier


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
