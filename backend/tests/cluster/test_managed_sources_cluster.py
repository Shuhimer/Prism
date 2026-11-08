from ..support.connectors import configure_connectors
"""Real PostgreSQL transactions + S3 immutable blobs; no HTTP ports needed."""
import json
import os
import sqlite3
from uuid import uuid5,NAMESPACE_URL
import pytest
from fastapi import HTTPException
from app import managed_sources as m,storage,execution
from app.cluster import db,repository,operations,blobs
from app.cluster.context import scope,Attempt
from app.query_models import TableQuery

from ..support.cluster_managed import managed_database, complete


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
        config=__import__('app.connectors',fromlist=['config']).config();config['source']['tables']=[]
        configure_connectors(monkeypatch, config)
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


def test_scheduler_owner_can_follow_first_due_job(managed_database,tmp_path):
    """New 60-minute registration may be claimed before its creator submits refresh."""
    with storage.use_catalog(tmp_path/'scheduler.sqlite'),scope('owner','team'):
        source=m.create(m.Create(connection='source',table='main.facts',name='First due',refresh_interval_seconds=3600))
    with scope('dispatcher','system'):
        m.schedule_candidate({'workspace':'team','state':source})
    with storage.use_catalog(tmp_path/'scheduler.sqlite'),scope('owner','team'):
        active=m.detail(source['id'])['active_job'];assert active
        visible=repository.get(active);assert visible['id']==active
        row=repository.claim(active);assert row['actor']=='owner' and row['workspace']=='team'
        with scope('owner','team',Attempt(active,row['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+active).hex)):
            result=operations.execute(row['kind'],row['payload']);repository.finish(active,row['attempt'],result=result)
        assert repository.get(active)['status']=='succeeded'
        assert m.detail(source['id'])['current_version_id']==result['version_id']
        assert m.detail(source['id'])['refresh_interval_seconds']==3600
    with scope('owner','other'):
        with pytest.raises(HTTPException):repository.get(active)
        with pytest.raises(HTTPException):m.detail(source['id'])
