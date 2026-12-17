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
            # Recreate the pre-tracing table. A fresh schema alone masks missing ALTERs.
            conn.execute("ALTER TABLE prism_jobs DROP COLUMN request_id, DROP COLUMN request_route")
            conn.execute("""INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status)
                            VALUES ('prior','legacy','owner','demo','{}','prior-hash','succeeded')""")
            conn.execute("INSERT INTO prism_dashboards(workspace,id,name,widgets,actor) VALUES ('legacy','board','Keep me','[]','owner')")
        @contextmanager
        def connection():
            with psycopg.connect(target, row_factory=dict_row) as conn:
                with conn.transaction(): yield conn
        monkeypatch.setattr(db, 'connection', connection)
        db.migrate(); db.migrate()
        assert db.ready()
        with connection() as conn:
            assert conn.execute("SELECT to_regclass('prism_retention_cursors') AS name").fetchone()['name']
            conn.execute("DELETE FROM prism_migrations WHERE name='retention-cursors-v1'")
        assert not db.ready()
        db.migrate()
        assert db.ready()
        with connection() as conn:
            conn.execute("DELETE FROM prism_migrations WHERE name='dataset-relationships-v1'")
        assert db.migration_status()['missing_migrations'] == ['dataset-relationships-v1']
        assert not db.ready()
        db.migrate()
        assert db.ready()
        with connection() as conn:
            prior = conn.execute("SELECT * FROM prism_jobs WHERE id='prior'").fetchone()
            assert prior['request_id'] is None and prior['request_route'] is None
            assert prior['request_hash'] == 'prior-hash' and prior['status'] == 'succeeded'
            assert conn.execute("SELECT COUNT(*) AS n FROM prism_mcp_quota").fetchone()['n'] == 0
            assert conn.execute("SELECT name FROM prism_dashboards WHERE id='board'").fetchone()['name'] == 'Keep me'
            assert conn.execute("SELECT owner_subject,visibility FROM prism_board_access WHERE board_id='board'").fetchone() == {'owner_subject':'owner','visibility':'workspace'}
            assert {row['name'] for row in conn.execute('SELECT name FROM prism_migrations')} == {name for name, _ in db.migration_registry()}
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status) VALUES ('cancel','legacy','owner','demo','{}','x','cancelled')")
    finally:
        with psycopg.connect(original, autocommit=True) as conn:
            conn.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
