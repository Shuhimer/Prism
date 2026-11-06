"""Append-only integer cursor pilot against a real SQLite source."""
import sqlite3
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import managed_sources as managed, storage, execution
from app.query_models import TableQuery
from ..support.managed_sources import source, refresh


def create(**options):
    return managed.create(managed.Create(connection='source',table='main.facts',name='incremental',incremental={
        'key':'id','watermark':'watermark','overlap':2,'full_refresh_every':24,'append_only_confirmed':True,**options}))['id']


@pytest.fixture
def append_source(source):
    with sqlite3.connect(source) as conn:
        conn.execute('ALTER TABLE facts ADD COLUMN watermark INTEGER')
        conn.execute('UPDATE facts SET watermark=id*10')
    return source


def rows(identifier):
    return sorted(execution.query(identifier,TableQuery())['rows'],key=lambda row:row['id'])


def test_append_overlap_ties_dedup_noop_and_immutable_previous_version(append_source):
    identifier=create()
    assert refresh(identifier)['status']=='succeeded'
    initial=managed.detail(identifier);first=initial['current_version_id'];original=rows(first)
    assert initial['incremental_state']['cursor']=={'watermark':'20','key':'2'}
    with sqlite3.connect(append_source) as conn:
        conn.executemany('INSERT INTO facts VALUES (?,?,?,?)',[(3,'c',4.,20),(4,'d',5.,19),(5,'e',6.,30)])
    assert refresh(identifier)['status']=='succeeded'
    state=managed.detail(identifier)
    assert len(rows(identifier))==5 and rows(first)==original
    assert state['incremental_state']['cursor']=={'watermark':'30','key':'5'}
    assert state['history'][0]['incremental_refresh']['extracted_rows']==4
    assert state['history'][0]['incremental_refresh']['added_rows']==3
    current=state['current_version_id'];versions=len(state['versions'])
    assert refresh(identifier)['status']=='succeeded'
    unchanged=managed.detail(identifier)
    assert unchanged['current_version_id']==current and len(unchanged['versions'])==versions
    assert unchanged['history'][0]['incremental_refresh']['added_rows']==0


def test_late_outside_overlap_arrives_on_periodic_full_reconciliation(append_source):
    identifier=create(full_refresh_every=1)
    assert refresh(identifier)['status']=='succeeded'
    with sqlite3.connect(append_source) as conn:conn.execute('INSERT INTO facts VALUES (3,\'late\',4,5)')
    assert refresh(identifier)['status']=='succeeded'
    assert len(rows(identifier))==2
    assert refresh(identifier)['status']=='succeeded'
    assert len(rows(identifier))==3
    assert managed.detail(identifier)['history'][0]['incremental_refresh']['mode']=='full_reconcile'


@pytest.mark.parametrize('change',[
    "UPDATE facts SET value=100 WHERE id=2", "DELETE FROM facts WHERE id=2",
    "INSERT INTO facts VALUES (2,'duplicate',5,20)", "UPDATE facts SET watermark=NULL WHERE id=2",
])
def test_bad_append_contract_preserves_version_and_cursor(append_source,change):
    identifier=create();assert refresh(identifier)['status']=='succeeded'
    before=managed.detail(identifier)
    with sqlite3.connect(append_source) as conn:conn.execute(change)
    assert refresh(identifier)['status']=='failed'
    after=managed.detail(identifier)
    assert after['current_version_id']==before['current_version_id']
    assert after['incremental_state']==before['incremental_state']


def test_failed_publish_does_not_advance_cursor_and_retry_deduplicates(append_source):
    identifier=create();assert refresh(identifier)['status']=='succeeded'
    before=managed.detail(identifier)
    with sqlite3.connect(append_source) as conn:conn.execute("INSERT INTO facts VALUES (3,'c',4,30)")
    with managed.connection() as conn:
        state=managed.read(conn,identifier);payload=managed.reserve(conn,state,'interrupted')
    result=managed.run_refresh(payload)
    assert result['incremental_state']['cursor']['watermark']=='30'
    assert managed.detail(identifier)['incremental_state']==before['incremental_state']
    with pytest.raises(RuntimeError):
        with managed.connection() as conn:
            managed.finalize(conn,payload,'interrupted',result=result)
            raise RuntimeError('transaction interrupted')
    assert managed.detail(identifier)['incremental_state']==before['incremental_state']
    assert managed.detail(identifier)['current_version_id']==before['current_version_id']
    with managed.connection() as conn:managed.finalize(conn,payload,'interrupted',error='response lost')
    assert refresh(identifier)['status']=='succeeded'
    after=managed.detail(identifier)
    assert len(rows(identifier))==3 and after['incremental_state']['cursor']=={'watermark':'30','key':'3'}
    with managed.connection() as conn:assert managed.finalize(conn,payload,'interrupted',result=result) is False
    assert managed.detail(identifier)['current_version_id']==after['current_version_id']


@pytest.mark.parametrize('sql',[
    'SELECT id FROM main.facts','SELECT * FROM main.facts WHERE id>0',
    'SELECT * FROM main.facts LIMIT 10','SELECT * FROM main.facts f',
    'SELECT * FROM main.facts JOIN main.facts b ON facts.id=b.id',
])
def test_arbitrary_queries_are_rejected_before_registration(append_source,sql):
    with pytest.raises(HTTPException):
        managed.create(managed.Create(connection='source',sql=sql,name='unsupported',incremental={
            'key':'id','watermark':'watermark','append_only_confirmed':True}))
    assert managed.listing()==[]


def test_integer_and_confirmation_contract_is_explicit(append_source):
    with pytest.raises(ValidationError):create(append_only_confirmed=False)
    with pytest.raises(HTTPException) as error:create(watermark='category')
    assert error.value.status_code==422
    assert managed.listing()==[]


def test_schema_change_and_restore_keep_cursor_consistent(append_source):
    from app import assets
    identifier=create();assert refresh(identifier)['status']=='succeeded'
    before=managed.detail(identifier)
    with sqlite3.connect(append_source) as conn:conn.execute("INSERT INTO facts VALUES (3,'c',4,30)")
    assert refresh(identifier)['status']=='succeeded'
    assets.restore_source_version(identifier,{'version_id':before['current_version_id'],
        'last_success_at':before['last_success_at'],'incremental_state':before['incremental_state']})
    assert managed.detail(identifier)['incremental_state']==before['incremental_state']
    assert refresh(identifier)['status']=='succeeded'
    assert len(rows(identifier))==3
    current=managed.detail(identifier)
    with sqlite3.connect(append_source) as conn:conn.execute('ALTER TABLE facts ADD COLUMN extra INTEGER')
    assert refresh(identifier)['status']=='failed'
    state=managed.detail(identifier)
    assert state['schema_change']['diff']['added'][0]['name']=='extra'
    assert state['current_version_id']==current['current_version_id']
    assert state['incremental_state']==current['incremental_state']


def test_large_integer_cursor_is_not_rounded_in_json(append_source):
    with sqlite3.connect(append_source) as conn:
        conn.execute('DELETE FROM facts')
        conn.execute("INSERT INTO facts VALUES (?,'large',1,?)",(9007199254740993,9007199254740995))
    identifier=create();assert refresh(identifier)['status']=='succeeded'
    assert managed.summary(managed.detail(identifier))['incremental_state']['cursor']=={
        'watermark':'9007199254740995','key':'9007199254740993'}


def test_http_simple_sql_registration_and_manual_full_reconciliation(append_source):
    import time
    from fastapi.testclient import TestClient
    from app.main import app
    from app import jobs
    with TestClient(app) as client:
        response=client.post('/api/managed-sources',json={'connection':'source','sql':'SELECT * FROM main.facts',
            'name':'pilot','incremental':{'key':'id','watermark':'watermark','append_only_confirmed':True}})
        assert response.status_code==200,response.text
        identifier=response.json()['id'];assert refresh(identifier)['status']=='succeeded'
        with sqlite3.connect(append_source) as conn:conn.execute("INSERT INTO facts VALUES (3,'late',3,1)")
        submitted=client.post(f'/api/managed-sources/{identifier}/refresh',json={'full_reconcile':True})
        assert submitted.status_code==202,submitted.text
        deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            job=jobs.get(submitted.json()['id'])
            if job['status'] in {'succeeded','failed'}:break
            time.sleep(.02)
        assert job['status']=='succeeded',job
        assert len(rows(identifier))==3
        assert managed.detail(identifier)['history'][0]['incremental_refresh']['mode']=='full_reconcile'


def test_actual_postgres_source_append_and_full_reconciliation(tmp_path,monkeypatch):
    """Opt-in real source DB, local metadata catalog; creates/drops only its own table."""
    import os
    from uuid import uuid4
    import psycopg
    from psycopg import sql
    from ..support.connectors import configure_connectors
    url=os.environ.get('PRISM_TEST_DATABASE_URL')
    if not url:pytest.skip('Set PRISM_TEST_DATABASE_URL to a disposable PostgreSQL database')
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'pg-source-catalog.sqlite')
    table='prism_incremental_'+uuid4().hex
    identifier_sql=sql.Identifier('public',table)
    with psycopg.connect(url,autocommit=True) as conn:
        conn.execute(sql.SQL('CREATE TABLE {} (id BIGINT PRIMARY KEY, watermark BIGINT NOT NULL, value DOUBLE PRECISION)').format(identifier_sql))
        try:
            conn.execute(sql.SQL('INSERT INTO {} VALUES (1,10,1),(2,20,2)').format(identifier_sql))
            configure_connectors(monkeypatch,{'pgpilot':{'kind':'postgres','dsn_env':'PRISM_TEST_DATABASE_URL','tables':['public.'+table]}})
            identifier=managed.create(managed.Create(connection='pgpilot',table='public.'+table,name='PG append pilot',incremental={
                'key':'id','watermark':'watermark','overlap':2,'full_refresh_every':1,'append_only_confirmed':True}))['id']
            assert refresh(identifier)['status']=='succeeded'
            initial=managed.detail(identifier);first=initial['current_version_id']
            conn.execute(sql.SQL('INSERT INTO {} VALUES (3,20,3),(4,19,4),(5,30,5)').format(identifier_sql))
            assert refresh(identifier)['status']=='succeeded'
            current=managed.detail(identifier)
            assert current['history'][0]['incremental_refresh']['mode']=='incremental'
            assert current['history'][0]['incremental_refresh']['extracted_rows']==4
            assert len(rows(identifier))==5 and len(rows(first))==2
            assert current['incremental_state']['cursor']=={'watermark':'30','key':'5'}
            conn.execute(sql.SQL('UPDATE {} SET value=100 WHERE id=5').format(identifier_sql))
            assert refresh(identifier)['status']=='failed'
            assert managed.detail(identifier)['current_version_id']==current['current_version_id']
            assert managed.detail(identifier)['incremental_state']==current['incremental_state']
            conn.execute(sql.SQL('UPDATE {} SET value=5 WHERE id=5').format(identifier_sql))
            conn.execute(sql.SQL('INSERT INTO {} VALUES (6,1,6)').format(identifier_sql))
            assert refresh(identifier)['status']=='succeeded'
            assert len(rows(identifier))==6
            assert managed.detail(identifier)['history'][0]['incremental_refresh']['mode']=='full_reconcile'
        finally:
            conn.execute(sql.SQL('DROP TABLE {}').format(identifier_sql))
