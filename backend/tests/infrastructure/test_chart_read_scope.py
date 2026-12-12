"""Chart-only SQLite leases are isolated and always revalidated at request boundaries."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
import sqlite3

import polars as pl
import pytest
from fastapi import HTTPException

from app import execution, storage
from app.charts import ChartConfig
from app.infrastructure.persistence import sqlite


def test_sequential_leases_reuse_handle_and_reset_connection_state(tmp_path):
    path = tmp_path / 'catalog.db'
    path.touch()
    with sqlite.reuse_connections():
        with sqlite.connection(path) as first:
            first.execute('CREATE TABLE sample (value INTEGER)')
            first.execute('INSERT INTO sample VALUES (1)')
            first.row_factory = sqlite3.Row
            assert first.execute('SELECT value FROM sample').fetchone()['value'] == 1
        with sqlite.connection(path) as second:
            assert second is first
            assert second.row_factory is None
            assert second.execute('SELECT value FROM sample').fetchone() == (1,)
    with pytest.raises(sqlite3.ProgrammingError):
        first.execute('SELECT 1')


def test_overlapping_nested_leases_use_distinct_handles(tmp_path):
    with sqlite.reuse_connections():
        with sqlite.connection(tmp_path / 'catalog.db') as first:
            with sqlite.connection(tmp_path / 'catalog.db') as second:
                assert second is not first
            with sqlite.connection(tmp_path / 'catalog.db') as reused:
                assert reused is second


def test_copied_context_on_another_thread_does_not_share_handle(tmp_path):
    path = tmp_path / 'catalog.db'
    with sqlite.reuse_connections():
        with sqlite.connection(path) as first:
            context = copy_context()
            with ThreadPoolExecutor(max_workers=1) as pool:
                second = pool.submit(context.run, lambda: _lease_identity(path)).result()
            assert second != id(first)


def test_copied_context_after_scope_exit_does_not_reuse_retired_handle(tmp_path):
    path = tmp_path / 'catalog.db'
    with sqlite.reuse_connections():
        with sqlite.connection(path) as first:
            first.execute('CREATE TABLE sample(value)')
        context = copy_context()
    second = context.run(lambda: _lease_identity(path))
    assert second != id(first)


def _lease_identity(path):
    with sqlite.connection(path) as connection:
        return id(connection)


def test_catalog_replacement_and_path_isolation_do_not_reuse_stale_handle(tmp_path):
    path = tmp_path / 'catalog.db'
    other = tmp_path / 'other.db'
    with sqlite.reuse_connections():
        with sqlite.connection(path) as original:
            original.execute('CREATE TABLE sample(value)')
        with sqlite.connection(other) as separate:
            assert separate is not original
        path.unlink()
        with sqlite.connection(path) as recreated:
            assert recreated is not original
            recreated.execute('CREATE TABLE sample(value)')


def test_failed_lease_is_closed_and_not_returned_to_idle_pool(tmp_path):
    path = tmp_path / 'catalog.db'
    with sqlite.connection(path) as setup:
        setup.execute('CREATE TABLE sample(value)')
    with sqlite.reuse_connections():
        with pytest.raises(RuntimeError):
            with sqlite.connection(path) as failed:
                failed.execute('INSERT INTO sample VALUES (1)')
                raise RuntimeError('abort lease')
        with pytest.raises(sqlite3.ProgrammingError):
            failed.execute('SELECT 1')
        with sqlite.connection(path) as recovered:
            assert recovered is not failed
            assert recovered.execute('SELECT count(*) FROM sample').fetchone()[0] == 0


@pytest.fixture
def chart_source(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    path = tmp_path / 'points.parquet'
    pl.DataFrame({'x': range(1000), 'y': range(1000), 'g': ['a'] * 500 + ['b'] * 500}).write_parquet(path)
    return storage.register('points', {'kind': 'file', 'path': 'points.parquet'})['id']


@pytest.mark.parametrize('backend', ['polars', 'duckdb'])
@pytest.mark.parametrize('kind', ['scatter', 'bar'])
def test_chart_profile_and_sqlite_handle_are_reused_per_call(chart_source, monkeypatch, backend, kind):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', backend)
    config = (ChartConfig(kind='scatter', x='x', y='y', max_points=20)
              if kind == 'scatter' else ChartConfig(kind='bar', x='g', y='y'))
    original_get = storage.get
    original_connect = sqlite.sqlite3.connect
    gets = []
    connects = []

    def counted_get(identifier):
        gets.append(identifier)
        return original_get(identifier)

    def counted_connect(*args, **kwargs):
        connects.append(args[0] if args else kwargs.get('database'))
        return original_connect(*args, **kwargs)

    monkeypatch.setattr(storage, 'get', counted_get)
    monkeypatch.setattr(sqlite.sqlite3, 'connect', counted_connect)
    for _ in range(2):
        gets.clear()
        connects.clear()
        result = execution.chart(chart_source, config)
        assert result['source_rows'] == 1000
        assert len(gets) == 1
        assert len(connects) == 1


def test_chart_cache_hit_rechecks_authorization(chart_source, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'duckdb')
    config = ChartConfig(kind='scatter', x='x', y='y', max_points=20)
    first = execution.chart(chart_source, config)
    assert execution.chart(chart_source, config)['data'] == first['data']

    original_authorize = storage.authorize_payload
    checks = []

    def revoked(payload):
        checks.append(payload)
        if payload.get('identifier') == chart_source:
            raise HTTPException(410, 'deleted between chart calls')
        return original_authorize(payload)

    monkeypatch.setattr(storage, 'authorize_payload', revoked)
    with pytest.raises(HTTPException) as error:
        execution.chart(chart_source, config)
    assert error.value.status_code == 410
    assert checks


def test_cached_chart_profile_returns_copy_and_rechecks_authorization(chart_source, monkeypatch):
    original_authorize = storage.authorize_payload
    checks = []

    def counted_authorize(payload):
        checks.append(payload)
        return original_authorize(payload)

    monkeypatch.setattr(storage, 'authorize_payload', counted_authorize)

    @storage.chart_entry
    def read_twice():
        first = storage.chart_profile(chart_source)
        first['columns'][0]['name'] = 'caller mutation'
        second = storage.chart_profile(chart_source)
        return second

    result = read_twice()
    assert result['columns'][0]['name'] == 'x'
    assert any(payload.get('identifier') == chart_source for payload in checks)


def test_cluster_chart_reuses_projected_profile_and_rechecks_visibility(monkeypatch):
    from app import assets, managed_sources
    from app.cluster import repository
    from app.features.visualization.point_sampling import complete_coordinates

    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    monkeypatch.setattr(managed_sources, 'resolve', lambda identifier: (identifier, None))
    projections = []
    hidden = set()

    def visible(kind, identifier):
        if kind == 'dataset' and identifier in hidden:
            raise HTTPException(410, 'hidden')

    def row(identifier, *, projection):
        projections.append(projection)
        result = {'definition': {'kind': 'file'}}
        if projection == 'chart':
            result['profile'] = {'rows': 5, 'columns': [{'name': 'x', 'dtype': 'BIGINT'}],
                                 'summary': [{'column': 'x', 'count': 5}]}
        return result

    monkeypatch.setattr(assets, 'visible', visible)
    monkeypatch.setattr(repository, 'dataset_row', row)

    @storage.chart_entry
    def read_twice(identifier):
        first = storage.chart_profile(identifier)
        first['summary'][0]['count'] = 0
        second = storage.chart_profile(identifier)
        assert complete_coordinates(second, ['x'])
        hidden.add(identifier)
        with pytest.raises(HTTPException) as error:
            storage.chart_profile(identifier)
        assert error.value.status_code == 410
        hidden.remove(identifier)

    read_twice('cluster-id')
    read_twice('cluster-id')
    assert projections == ['chart', 'definition', 'chart', 'definition']


def test_cluster_chart_admission_checks_access_before_queue_without_reading_a_profile(monkeypatch):
    from app import assets
    from app.charts import ChartRequest
    from app.features.datasets import api

    calls = []
    monkeypatch.setattr(api, 'enabled', lambda: True)
    def read(identifier):
        calls.append(('read', identifier))
        if identifier == 'hidden':
            raise HTTPException(404, 'hidden')
        return {'kind': 'file'}
    monkeypatch.setattr(assets, 'visible', lambda *args: None)
    monkeypatch.setattr(storage, 'definition', read)
    monkeypatch.setattr(storage, 'get', lambda *args, **kwargs: pytest.fail('Admission read a profile'))
    monkeypatch.setattr(api, 'enqueue', lambda kind, payload, key: calls.append((kind, payload['identifier'])))
    spec = ChartRequest(kind='bar', x='group', y='sales')
    api.chart('visible', spec, 'key')
    with pytest.raises(HTTPException):
        api.chart('hidden', spec, 'key')
    assert calls == [('read', 'visible'), ('chart', 'visible'), ('read', 'hidden')]
