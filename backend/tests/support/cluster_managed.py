"""Isolated PostgreSQL/S3 fixture and refresh helper shared by cluster suites."""
from .connectors import configure_connectors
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
from app import managed_sources as m
from app.cluster import db,repository,operations,blobs
from app.cluster.context import scope,Attempt

@pytest.fixture
def managed_database(tmp_path,monkeypatch):
    if os.environ.get('PRISM_RUN_CLUSTER_TESTS')!='1': pytest.skip('Requires local PostgreSQL/S3 infrastructure')
    config=json.loads((Path(__file__).resolve().parents[3]/'.cluster-local/env.json').read_text())
    base=config['PRISM_DATABASE_URL'];schema='managed_test_'+uuid4().hex
    with psycopg.connect(base,autocommit=True) as conn:conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    try:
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
        configure_connectors(monkeypatch, {'source':entry,'alias':entry})
        db.migrate()
        try:blobs.client().head_bucket(Bucket=blobs.bucket())
        except Exception:blobs.client().create_bucket(Bucket=blobs.bucket())
        with blobs.cache_scope(): yield source
    finally:
        if db.pool.cache_info().currsize: db.pool().close()
        db.pool.cache_clear();blobs.client.cache_clear()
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
