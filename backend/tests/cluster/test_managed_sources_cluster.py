"""Real PostgreSQL transactions + S3 immutable blobs; no HTTP ports needed."""
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4,uuid5,NAMESPACE_URL
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest
from fastapi import HTTPException
from app import managed_sources as m,storage,execution
from app.cluster import db,repository,operations,blobs
from app.cluster.context import scope,Attempt
from app.query_models import TableQuery

@pytest.fixture
def managed_database(tmp_path,monkeypatch):
    if os.environ.get('PRISM_RUN_CLUSTER_TESTS')!='1': pytest.skip('Requires local PostgreSQL/S3 infrastructure')
    config=json.loads((Path(__file__).resolve().parents[3]/'.cluster-local/env.json').read_text())
    base=config['PRISM_DATABASE_URL'];schema='managed_test_'+uuid4().hex
    with psycopg.connect(base,autocommit=True) as conn:conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    if db.pool.cache_info().currsize:db.pool().close()
    db.pool.cache_clear()
    for key,value in config.items():monkeypatch.setenv(key,value)
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    monkeypatch.setenv('DATA_VIZ_DATA_DIR',str(tmp_path/'scratch'))
    monkeypatch.setenv('PRISM_DATABASE_URL',make_conninfo(base,options='-csearch_path='+schema))
    monkeypatch.setenv('PRISM_JWT_ISSUER','test');monkeypatch.setenv('PRISM_JWT_AUDIENCE','test')
    source=tmp_path/'source.sqlite'
    with sqlite3.connect(source) as conn:
        conn.execute('CREATE TABLE facts(id INTEGER,value FLOAT)')
        conn.executemany('INSERT INTO facts VALUES (?,?)',[(1,2.0),(2,4.0)])
    monkeypatch.setenv('PRISM_TEST_MANAGED_DSN','sqlite:///file:'+str(source)+'?mode=ro&uri=true')
    entry={'kind':'sqlite','dsn_env':'PRISM_TEST_MANAGED_DSN','tables':['main.facts'],'workspaces':['team','other']}
    monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps({'source':entry,'alias':entry}))
    db.migrate()
    try:
        try:blobs.client().head_bucket(Bucket=blobs.bucket())
        except Exception:blobs.client().create_bucket(Bucket=blobs.bucket())
        with blobs.cache_scope(): yield source
    finally:
        db.pool().close();db.pool.cache_clear();blobs.client.cache_clear()
        with psycopg.connect(base,autocommit=True) as conn:conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


def complete(identifier,expect_failure=False):
    job=m.submit_refresh(identifier);row=repository.claim(job['id']);assert row
    with scope(row['actor'],row['workspace'],Attempt(row['id'],row['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+row['id']).hex)):
        try:
            result=operations.execute(row['kind'],row['payload'])
        except HTTPException:
            if not expect_failure: raise
            repository.finish(row['id'],row['attempt'],error=m.ERROR)
            return repository.get(row['id'])
        repository.finish(row['id'],row['attempt'],result=result)
    return repository.get(row['id'])


def test_cluster_publish_pin_cache_schema_and_scope(managed_database,tmp_path,monkeypatch):
    with storage.use_catalog(tmp_path/'worker.sqlite'),scope('owner','team'):
        state=m.create(m.Create(connection='source',table='main.facts',name='facts'));identifier=state['id']
        assert complete(identifier)['status']=='succeeded'
        first=m.detail(identifier)['current_version_id']
        chart_payload={'identifier':identifier,'spec':{'kind':'bar','x':'id','y':'value'}}
        old_job=repository.submit('chart',chart_payload)
        old_raw=repository.get(old_job['id'],raw=True)
        assert old_raw['payload']['_dataset_pins'][identifier]==first
        with sqlite3.connect(managed_database) as conn:conn.execute('UPDATE facts SET value=99')
        assert complete(identifier)['status']=='succeeded'
        second=m.detail(identifier)['current_version_id'];assert second!=first
        new_job=repository.submit('chart',chart_payload)
        assert new_job['id']!=old_job['id']
        assert repository.get(new_job['id'],raw=True)['payload']['_dataset_pins'][identifier]==second
        assert execution.query(first,TableQuery())['rows']!=execution.query(identifier,TableQuery())['rows']
        last_success=m.detail(identifier)['last_success_at']
        with sqlite3.connect(managed_database) as conn:conn.execute('ALTER TABLE facts ADD COLUMN bad TEXT')
        assert complete(identifier,expect_failure=True)['status']=='failed'
        assert m.detail(identifier)['current_version_id']==second
        assert m.detail(identifier)['last_success_at']==last_success
        assert len(storage.list_datasets())==1
        config=json.loads(os.environ['PRISM_EXTERNAL_CONNECTORS']);config['source']['tables']=[]
        monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps(config))
        with pytest.raises(HTTPException):repository.get(old_job['id'])
        with pytest.raises(HTTPException):execution.query(first,TableQuery())
    with scope('owner','other'):
        with pytest.raises(HTTPException):storage.get(identifier)
        with pytest.raises(HTTPException):storage.get(first)


def test_cluster_admission_cancel_fencing_and_explicit_recovery(managed_database,tmp_path):
    with storage.use_catalog(tmp_path/'worker.sqlite'),scope('owner','team'):
        first=m.create(m.Create(connection='source',table='main.facts',name='a'))
        second=m.create(m.Create(connection='alias',table='main.facts',name='b'))
        job=m.submit_refresh(first['id'])
        with pytest.raises(HTTPException):m.submit_refresh(second['id'])
        row=repository.claim(job['id']);assert row
        repository.cancel(job['id'])
        assert m.detail(first['id'])['active_job']==job['id']
        with scope('owner','team',Attempt(job['id'],row['attempt'],'unused')):
            with pytest.raises(repository.LostLease):repository.finish(job['id'],row['attempt'],result={})
        with pytest.raises(HTTPException):m.release_admission(first['id'],m.Release())
        m.release_admission(first['id'],m.Release(confirmed_source_idle=True))
        assert m.detail(first['id'])['active_job'] is None
        next_job=m.submit_refresh(second['id'])
        repository.cancel(next_job['id'])
        assert m.detail(second['id'])['active_job'] is None


def test_real_concurrent_submit_and_schedule_finish_preserve_state(managed_database,tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    with storage.use_catalog(tmp_path/'worker.sqlite'),scope('owner','team'):
        state=m.create(m.Create(connection='source',table='main.facts',name='a'))
        alias=m.create(m.Create(connection='alias',table='main.facts',name='b'))
        barrier=threading.Barrier(2)
        def submit(identifier):
            with scope('owner','team'):
                barrier.wait(timeout=5)
                try:return m.submit_refresh(identifier)
                except HTTPException as exc:return exc.status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(submit,item['id']) for item in (state,alias)]
            outcomes=[f.result(timeout=10) for f in futures]
        accepted=[value for value in outcomes if isinstance(value,dict)]
        assert len(accepted)==1 and outcomes.count(409)==1
        row=repository.claim(accepted[0]['id']);assert row
        identifier=row['payload']['source_id']
        job_attempt=Attempt(row['id'],row['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+row['id']).hex)
        with scope('owner','team',job_attempt):result=operations.execute(row['kind'],row['payload'])
        barrier=threading.Barrier(2)
        def update_schedule():
            with scope('owner','team'):
                barrier.wait(timeout=5)
                return m.schedule(identifier,m.Schedule(refresh_interval_seconds=300))
        def finish_refresh():
            with scope('owner','team',job_attempt):
                barrier.wait(timeout=5)
                repository.finish(row['id'],row['attempt'],result=result)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(update_schedule),pool.submit(finish_refresh)]
            for future in futures:future.result(timeout=10)
        final=m.detail(identifier)
        assert final['status']=='succeeded' and final['refresh_interval_seconds']==300
        assert final['current_version_id']==result['version_id'] and final['next_due_at']>m.now()
        assert m.submit_refresh(identifier,due_only=True) is None
