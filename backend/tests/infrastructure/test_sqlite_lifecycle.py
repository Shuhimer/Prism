import sqlite3
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import accounts, managed_sources, storage
from app.infrastructure.persistence.sqlite import connection, ensure_schema


def test_transaction_commits_rolls_back_and_always_closes(tmp_path):
    path = tmp_path / 'test.db'
    with connection(path) as handle:
        handle.execute('CREATE TABLE values_table (value INTEGER)')
        handle.execute('INSERT INTO values_table VALUES (1)')
    with pytest.raises(sqlite3.ProgrammingError):
        handle.execute('SELECT 1')
    with pytest.raises(ValueError):
        with connection(path) as failed:
            failed.execute('INSERT INTO values_table VALUES (2)')
            raise ValueError('abort')
    with pytest.raises(sqlite3.ProgrammingError):
        failed.execute('SELECT 1')
    with connection(path) as reopened:
        assert reopened.execute('SELECT value FROM values_table').fetchall() == [(1,)]


def test_schema_is_atomic_idempotent_and_recreated_catalog_is_initialized(tmp_path):
    path = tmp_path / 'test.db'
    script = 'CREATE TABLE IF NOT EXISTS feature (value INTEGER);'
    for _ in range(2):
        with connection(path) as handle:
            ensure_schema(handle, 'feature', script)
            trace = []
            handle.set_trace_callback(trace.append)
            ensure_schema(handle, 'feature', script)
            assert not any('CREATE TABLE IF NOT EXISTS feature' in sql for sql in trace)
            with pytest.raises(sqlite3.OperationalError):
                ensure_schema(handle, 'failed', 'CREATE TABLE temporary_feature (value INTEGER); INVALID SQL;')
            assert not handle.execute("SELECT name FROM sqlite_master WHERE name='temporary_feature'").fetchall()
            assert not handle.execute("SELECT name FROM prism_local_schemas WHERE name='failed'").fetchall()
        path.unlink()


def test_schema_initialization_concurrent_process_equivalent_connections(tmp_path):
    path = tmp_path / 'test.db'
    def initialize(_):
        with connection(path) as handle:
            ensure_schema(handle, 'feature', 'CREATE TABLE IF NOT EXISTS feature (value INTEGER);')
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(initialize, range(12)))
    with connection(path) as handle:
        assert handle.execute('SELECT count(*) FROM prism_local_schemas').fetchone()[0] == 1


def test_feature_initialization_survives_catalog_replacement(tmp_path, monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE', raising=False)
    path = tmp_path / 'catalog.db'
    with storage.use_catalog(path):
        for _ in range(2):
            with accounts.connection() as handle:
                assert handle.execute('SELECT count(*) FROM prism_accounts').fetchone()[0] == 0
            with managed_sources.connection(readonly=True) as handle:
                assert handle.execute('SELECT count(*) FROM prism_managed_sources').fetchone()[0] == 0
            path.unlink()
