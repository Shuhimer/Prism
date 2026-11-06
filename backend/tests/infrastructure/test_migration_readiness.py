"""Every registered migration is required, including future additive migrations."""
from contextlib import contextmanager
from app.cluster import db


def fake_database(monkeypatch, applied, schema=True, tables=True):
    class Cursor:
        def __init__(self, rows): self.rows = rows
        def fetchone(self): return self.rows[0] if self.rows else None
        def __iter__(self): return iter(self.rows)
    class Connection:
        def execute(self, query):
            if 'to_regclass' in query:
                return Cursor([{'schema_table':'prism_schema' if tables else None,
                                'migrations_table':'prism_migrations' if tables else None}])
            if 'SELECT version' in query: return Cursor([{'version':3}] if schema else [])
            assert query == 'SELECT name FROM prism_migrations'
            return Cursor([{'name':name} for name in applied])
    @contextmanager
    def connection(): yield Connection()
    monkeypatch.setattr(db, 'connection', connection)


def test_each_registered_migration_is_required(monkeypatch):
    names = [name for name, _ in db.migration_registry()]
    assert names and len(names) == len(set(names))
    for missing in names:
        fake_database(monkeypatch, set(names) - {missing})
        assert db.migration_status() == {'ready':False, 'schema_version_ready':True,
                                         'missing_migrations':[missing]}
        assert not db.ready()


def test_newly_registered_migration_is_required_automatically(monkeypatch):
    original = db.migration_registry()
    monkeypatch.setattr(db, 'migration_registry', lambda: (*original, ('future-v1', lambda conn: None)))
    fake_database(monkeypatch, {name for name, _ in original})
    assert db.migration_status()['missing_migrations'] == ['future-v1']
    assert not db.ready()


def test_ready_allows_unknown_future_markers_but_requires_base_schema(monkeypatch):
    names = {name for name, _ in db.migration_registry()} | {'future-version'}
    fake_database(monkeypatch, names)
    assert db.ready()
    fake_database(monkeypatch, names, schema=False)
    assert not db.ready()
    fake_database(monkeypatch, names, tables=False)
    status = db.migration_status()
    assert not status['ready'] and not status['schema_version_ready']
    assert status['missing_migrations'] == [name for name, _ in db.migration_registry()]
