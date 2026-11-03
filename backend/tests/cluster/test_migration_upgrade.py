"""Upgrade an independent v1 schema, preserving existing rows and IDs."""
from contextlib import contextmanager
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from app.cluster import db


def test_v1_upgrade_is_repeatable_and_preserves_boards(cluster, monkeypatch):
    import os
    from urllib.parse import urlsplit, urlunsplit
    original = os.environ['PRISM_DATABASE_URL']
    name = 'prism_migration_' + uuid4().hex
    target = urlunsplit(urlsplit(original)._replace(path='/' + name))
    with psycopg.connect(original, autocommit=True) as conn:
        conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        with psycopg.connect(target) as conn:
            conn.execute(db.SCHEMA)
            conn.execute("INSERT INTO prism_dashboards(workspace,id,name,widgets,actor) VALUES ('legacy','board','Keep me','[]','owner')")
        @contextmanager
        def connection():
            with psycopg.connect(target, row_factory=dict_row) as conn:
                with conn.transaction(): yield conn
        monkeypatch.setattr(db, 'connection', connection)
        db.migrate(); db.migrate()
        assert db.ready()
        with connection() as conn:
            assert conn.execute("SELECT name FROM prism_dashboards WHERE id='board'").fetchone()['name'] == 'Keep me'
            assert conn.execute("SELECT owner_subject,visibility FROM prism_board_access WHERE board_id='board'").fetchone() == {'owner_subject':'owner','visibility':'workspace'}
            assert {row['name'] for row in conn.execute('SELECT name FROM prism_migrations')} == {
                'sharing-v2', 'query-cache-v1', 'scheduling-v1', 'uploads-v1',
                'managed-sources-v1', 'models-v1', 'ai-models-v1', 'accounts-v1','activity-v1','assets-v1','report-delivery-v1','localization-v1','dataset-semantics-v1','ai-call-budget-v1',
            }
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status) VALUES ('cancel','legacy','owner','demo','{}','x','cancelled')")
    finally:
        with psycopg.connect(original, autocommit=True) as conn:
            conn.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
