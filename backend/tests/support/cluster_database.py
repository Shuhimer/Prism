"""Isolated real PostgreSQL schema fixture shared by cluster test modules."""
import json
import os
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest
from app.cluster import db,cache,scheduling


@pytest.fixture
def database(monkeypatch):
    if os.environ.get('PRISM_RUN_CLUSTER_TESTS')!='1': pytest.skip('Requires local PostgreSQL infrastructure')
    config=({'DATA_VIZ_MODE':'cluster','PRISM_DATABASE_URL':os.environ['PRISM_TEST_DATABASE_URL']}
            if os.environ.get('PRISM_TEST_DATABASE_URL') else
            json.loads((Path(__file__).resolve().parents[3]/'.cluster-local/env.json').read_text()))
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



@pytest.fixture
def gc_database(cluster,monkeypatch):
    """Keep bounded GC scans independent of accumulated records in other suites.

    The live API/worker session keeps its own database; only this direct collector
    scenario switches to the uniquely created metadata database. No existing
    database or object-store namespace is cleared.
    """
    from urllib.parse import urlsplit,urlunsplit
    original=os.environ['PRISM_DATABASE_URL']
    name='prism_gc_test_'+uuid4().hex
    target=urlunsplit(urlsplit(original)._replace(path='/'+name))
    with psycopg.connect(original,autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        if db.pool.cache_info().currsize:db.pool().close()
        db.pool.cache_clear()
        monkeypatch.setenv('PRISM_DATABASE_URL',target)
        db.migrate()
        yield
    finally:
        if db.pool.cache_info().currsize:db.pool().close()
        db.pool.cache_clear()
        with psycopg.connect(original,autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
