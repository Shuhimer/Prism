"""Actual PostgreSQL migration/version concurrency; chart arithmetic is tested locally."""
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from uuid import uuid4
import pytest
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from fastapi import HTTPException
from app import accounts,storage,engine
from app.cluster import db
from app.cluster.context import scope
from app.features.metrics import service
from app.features.metrics.schemas import Definition


@pytest.fixture
def metric_database(monkeypatch):
    base=os.environ.get('PRISM_TEST_DATABASE_URL')
    if not base:pytest.skip('Set PRISM_TEST_DATABASE_URL for an isolated PostgreSQL schema')
    namespace='metric_'+uuid4().hex
    with psycopg.connect(base,autocommit=True) as conn:
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(namespace)))
    @contextmanager
    def connection():
        with psycopg.connect(make_conninfo(base,options='-csearch_path='+namespace),row_factory=dict_row) as conn:
            with conn.transaction():yield conn
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    monkeypatch.setenv('PRISM_WORKSPACE_ADMINS','{"metric-team":["admin"]}')
    monkeypatch.setattr(db,'connection',connection)
    # Source numerical execution is covered by Polars/DuckDB/managed-source
    # integration tests. Here isolate metadata persistence from object storage.
    profile={'rows':2,'columns':[{'name':'id','dtype':'BIGINT'},{'name':'revenue','dtype':'DOUBLE'},{'name':'region','dtype':'VARCHAR'}]}
    monkeypatch.setattr(storage,'get',lambda identifier:profile)
    monkeypatch.setattr(storage,'definition',lambda identifier:{'kind':'file'})
    monkeypatch.setattr(storage,'resolve_identifier',lambda identifier:identifier)
    monkeypatch.setattr(engine,'source',lambda identifier:"SELECT 1 AS id,10.0 AS revenue,'East' AS region UNION ALL SELECT 2,20.0,'West'")
    try:
        db.migrate();db.migrate()
        assert db.ready()
        yield
    finally:
        with psycopg.connect(base,autocommit=True) as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(namespace)))


def spec(name='Revenue'):
    return Definition(data_policy='snapshot',name=name,dataset_id='source',measure='revenue',grain_columns=['id'])


def test_pg_version_storage_authorization_and_bounded_catalog(metric_database):
    with scope('owner','metric-team'):
        value=service.save(spec())
        assert value['version']==1
        assert service.get(value['id'],1)['dataset_pins']=={'source':'source'}
        assert service.catalog(limit=1)['metrics'][0]['id']==value['id']
    with scope('reader','metric-team'):
        assert not service.get(value['id'],1)['can_edit']
        with pytest.raises(HTTPException) as error:service.save(spec(),value['id'],1)
        assert error.value.status_code==403
    with scope('owner','another-team'):
        with pytest.raises(HTTPException) as error:service.get(value['id'],1)
        assert error.value.status_code==404
    with scope('admin','metric-team'):
        revised=service.save(spec('Approved Revenue'),value['id'],1)
        assert revised['version']==2
        assert service.get(value['id'],1)['name']=='Revenue'


def test_pg_concurrent_revisions_have_single_winner(metric_database):
    with scope('owner','metric-team'):value=service.save(spec())
    def revise(name):
        with scope('owner','metric-team'):
            try:return service.save(spec(name),value['id'],1)['version']
            except HTTPException as exc:return exc.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(revise,['A','B']))
    assert sorted(results)==[2,409]
    with scope('owner','metric-team'):
        assert service.get(value['id'],2)['latest_version']==2
        assert service.get(value['id'],1)['name']=='Revenue'
