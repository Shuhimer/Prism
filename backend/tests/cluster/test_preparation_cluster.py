"""Preparation uses real PostgreSQL publication, S3 blobs and pinned parents."""
import json
import os
import sqlite3
from uuid import uuid5,NAMESPACE_URL
import pytest
from fastapi import HTTPException
from test_managed_sources_cluster import managed_database, complete
from app import managed_sources as managed, preparation, storage, execution
from app.cluster import repository,operations
from app.cluster.context import scope,Attempt
from app.query_models import TableQuery


def test_prepare_job_pins_source_and_revalidates_lineage(managed_database,tmp_path,monkeypatch):
    with storage.use_catalog(tmp_path/'worker.sqlite'),scope('owner','team'):
        source=managed.create(managed.Create(connection='source',table='main.facts',name='facts'))
        assert complete(source['id'])['status']=='succeeded'
        physical=managed.detail(source['id'])['current_version_id']
        spec=preparation.Recipe(name='prepared',expected_version=physical,mode='workflow',nodes=[{'name':'계산','steps':[{'kind':'calculate','expression':'col("value") * 2','output':'doubled'}]},{'name':'필터','steps':[{'kind':'filter','expression':'col("doubled") > 0'}]}])
        job=repository.submit('prepare',{'identifier':source['id'],'spec':spec.model_dump()})
        with sqlite3.connect(managed_database) as conn:conn.execute('UPDATE facts SET value=99')
        assert complete(source['id'])['status']=='succeeded'
        row=repository.claim(job['id']);assert row
        attempt=Attempt(row['id'],row['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+row['id']).hex)
        with scope('owner','team',attempt):
            result=operations.execute(row['kind'],row['payload'])
            repository.finish(row['id'],row['attempt'],result=result)
        identifier=result['dataset_id']
        assert [r['doubled'] for r in execution.query(identifier,TableQuery())['rows']]==[4,8]
        assert storage.get(identifier)['preparation']['source_version']==physical
        config=json.loads(os.environ['PRISM_EXTERNAL_CONNECTORS']);config['source']['tables']=[]
        monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps(config))
        with pytest.raises(HTTPException):execution.query(identifier,TableQuery())
        with pytest.raises(HTTPException):repository.get(job['id'])
        assert identifier not in [d['id'] for d in storage.list_datasets()]
    with scope('owner','other'):
        with pytest.raises(HTTPException):storage.get(identifier)


def test_dag_second_source_pinned_and_permission_revocation(managed_database,tmp_path,monkeypatch):
    config=json.loads(os.environ['PRISM_EXTERNAL_CONNECTORS']);config['secondary']=dict(config['source'])
    monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps(config))
    with storage.use_catalog(tmp_path/'worker.sqlite'),scope('owner','team'):
        left=managed.create(managed.Create(connection='source',table='main.facts',name='left'))
        right=managed.create(managed.Create(connection='secondary',table='main.facts',name='right'))
        assert complete(left['id'])['status']=='succeeded' and complete(right['id'])['status']=='succeeded'
        left_version=managed.detail(left['id'])['current_version_id'];right_version=managed.detail(right['id'])['current_version_id']
        spec=preparation.Recipe(name='combined',expected_version=left_version,mode='dag',target='merged',graph=[
            {'id':'right','mode':'source','dataset_id':right['id'],'source_version':right_version},
            {'id':'merged','mode':'concat','right_parent':'right'}])
        job=repository.submit('prepare',{'identifier':left['id'],'spec':spec.model_dump()})
        with sqlite3.connect(managed_database) as conn:conn.execute('UPDATE facts SET value=99')
        assert complete(right['id'])['status']=='succeeded'
        row=repository.claim(job['id']);attempt=Attempt(row['id'],row['attempt'],uuid5(NAMESPACE_URL,'prism-result:'+row['id']).hex)
        with scope('owner','team',attempt):
            result=operations.execute(row['kind'],row['payload']);repository.finish(row['id'],row['attempt'],result=result)
        identifier=result['dataset_id']
        assert sorted(r['value'] for r in execution.query(identifier,TableQuery())['rows'])==[2,2,4,4]
        assert set(storage.get(identifier)['preparation']['source_versions'])=={left_version,right_version}
        config['secondary']['tables']=[];monkeypatch.setenv('PRISM_EXTERNAL_CONNECTORS',json.dumps(config))
        assert storage.get(left['id'])
        with pytest.raises(HTTPException):execution.query(identifier,TableQuery())
        with pytest.raises(HTTPException):repository.get(job['id'])
        assert identifier not in [d['id'] for d in storage.list_datasets()]
