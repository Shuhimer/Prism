"""Parsed metadata reuse must keep database reads authoritative and callers isolated."""
import json
import sqlite3
from contextlib import contextmanager

from app import storage


def test_profile_cache_returns_isolated_values_and_tracks_persisted_json(tmp_path):
    path = tmp_path / 'catalog.db'
    with storage.use_catalog(path):
        with storage.connect() as connection:
            connection.execute(
                'INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) '
                'VALUES (?,?,?,?,?,?,?,?)',
                ('dataset', 'sample', 'now', 2, 1, b'', json.dumps({'kind': 'file'}),
                 json.dumps({'rows': 2, 'columns': [{'name': 'value', 'dtype': 'INTEGER'}], 'preview': []})),
            )

        first = storage.get('dataset')
        first['columns'][0]['name'] = 'caller mutation'
        first['preview'].append({'value': 99})
        second = storage.get('dataset')
        assert second['columns'][0]['name'] == 'value'
        assert second['preview'] == []

        changed_profile = {'rows': 7, 'columns': [{'name': 'value', 'dtype': 'INTEGER'}], 'preview': []}
        with storage.connect() as connection:
            connection.execute('UPDATE datasets SET rows=?,profile_json=? WHERE id=?',
                               (7, json.dumps(changed_profile), 'dataset'))
        assert storage.get('dataset')['rows'] == 7


def test_connect_migrates_legacy_columns_once_and_reinitializes_recreated_catalog(tmp_path, monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE', raising=False)
    path = tmp_path / 'legacy.db'
    with sqlite3.connect(path) as connection:
        connection.execute(
            'CREATE TABLE datasets (id TEXT PRIMARY KEY,name TEXT NOT NULL,created_at TEXT NOT NULL,'
            'rows INTEGER,columns INTEGER,content BLOB NOT NULL)'
        )

    with storage.use_catalog(path):
        with storage.connect() as connection:
            columns = {row[1] for row in connection.execute('PRAGMA table_info(datasets)')}
            assert {'definition', 'profile_json'} <= columns

        original = storage.sqlite_connection

        @contextmanager
        def traced_connection(catalog_path):
            with original(catalog_path) as connection:
                statements = []
                connection.set_trace_callback(statements.append)
                yield connection
                assert not any('PRAGMA TABLE_INFO' in statement.upper() for statement in statements)

        monkeypatch.setattr(storage, 'sqlite_connection', traced_connection)
        with storage.connect() as connection:
            connection.execute('SELECT 1')

        monkeypatch.setattr(storage, 'sqlite_connection', original)
        path.unlink()
        with storage.connect() as connection:
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            assert {'datasets', 'job_dataset_pins', 'jobs', 'prism_local_schemas'} <= names
            columns = {row[1] for row in connection.execute('PRAGMA table_info(datasets)')}
            assert {'definition', 'profile_json'} <= columns
