"""Protect single-request metadata and source work from accidental duplication."""
from contextlib import contextmanager

import polars as pl
import pytest

from app import execution, relational, storage
from app.agent import AnalysisExecutionTool
from app.analysis import AnalysisConfig
from app.charts import ChartConfig
from app.features.agent_support.analysis_validation import assess
from app.features.datasets import distributions
from app.features.datasets.distributions import DistributionRequest
from app.infrastructure.persistence import sqlite
from app.query_models import CrossFilter, JoinKey, JoinSpec, TableQuery


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    path = tmp_path / 'source.parquet'
    pl.DataFrame({
        'key': [1, 2, 3, 4, 5, 6],
        'x': [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        'g': ['a', 'b', 'a', 'b', 'a', 'c'],
    }).write_parquet(path)
    return storage.register('source', {'kind': 'file', 'path': 'source.parquet'})['id']


def counters(monkeypatch, get=True):
    counts = {'connect': 0, 'get': [], 'dimensions': []}
    original_connect = sqlite.sqlite3.connect
    original_get = storage.get

    def counted_connect(*args, **kwargs):
        counts['connect'] += 1
        return original_connect(*args, **kwargs)

    def counted_get(identifier, **kwargs):
        counts['get'].append(identifier)
        if kwargs.get('dimensions_only'):
            counts['dimensions'].append(identifier)
        return original_get(identifier, **kwargs)

    monkeypatch.setattr(sqlite.sqlite3, 'connect', counted_connect)
    if get:
        monkeypatch.setattr(storage, 'get', counted_get)
    return counts


@pytest.mark.parametrize('backend', ['polars', 'duckdb'])
@pytest.mark.parametrize('filters,expected', [
    ([], 6),
    ([CrossFilter(column='g', operator='in', values=['a', 'c'])], 4),
    ([CrossFilter(column='g', operator='in', values=['missing'])], 0),
])
def test_table_queries_use_one_catalog_profile(source, monkeypatch, backend, filters, expected):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', backend)
    counts = counters(monkeypatch)
    result = execution.query(source, TableQuery(filters=filters))
    assert result['total_rows'] == expected
    assert counts['get'] == [source]
    assert counts['dimensions'] == [source]
    assert counts['connect'] == 1


def test_polars_join_query_reads_each_parent_profile_once(source, tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'polars')
    right_path = tmp_path / 'right.parquet'
    pl.DataFrame({'join_key': [1, 2, 3, 4, 5, 6], 'amount': [10., 20., 30., 40., 50., 60.]}).write_parquet(right_path)
    right = storage.register('right', {'kind': 'file', 'path': 'right.parquet'})['id']
    joined = relational.create_join(JoinSpec(
        name='combined', left_id=source, right_id=right,
        keys=[JoinKey(left='key', right='join_key')], how='inner',
    ))
    counts = counters(monkeypatch)
    result = execution.query(joined['id'], TableQuery())
    assert result['total_rows'] == 6
    assert sorted(counts['get']) == sorted([joined['id'], source, right])
    assert counts['dimensions'] == [joined['id']]
    assert counts['connect'] == 1


def test_polars_file_distribution_avoids_whole_profile_get(source, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'polars')
    counts = counters(monkeypatch)
    result = distributions.distribution(source, DistributionRequest(column='x', mode='all'))
    assert result['total_rows'] == 6
    assert counts['get'] == []
    assert counts['connect'] == 1


@pytest.mark.parametrize('column', ['x', 'g', 'empty'])
def test_explicit_all_matches_auto_with_one_fewer_source_collection(source, monkeypatch, column):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'polars')
    if column == 'empty':
        spec = lambda mode: DistributionRequest(column='x', mode=mode,
            filters=[CrossFilter(column='g', operator='in', values=['missing'])])
    else:
        spec = lambda mode: DistributionRequest(column=column, mode=mode)
    original_collect = __import__('app.polars_engine', fromlist=['collect']).collect
    calls = []

    def counted_collect(frame):
        calls.append(1)
        return original_collect(frame)

    monkeypatch.setattr('app.polars_engine.collect', counted_collect)
    auto = distributions.distribution(source, spec('auto'))
    auto_calls = len(calls)
    calls.clear()
    complete = distributions.distribution(source, spec('all'))
    all_calls = len(calls)
    assert {key: value for key, value in auto.items() if key not in {'engine'}} == {
        key: value for key, value in complete.items() if key not in {'engine'}
    }
    assert auto_calls == all_calls + 1


@pytest.mark.parametrize('selection,features', [('explicit', ['x']), ('all_columns', [])])
def test_agent_preflight_reuses_profile_for_explicit_and_all_columns(source, monkeypatch, selection, features):
    args = AnalysisExecutionTool(
        dataset_id=source,
        config=AnalysisConfig(method='descriptive', features=features),
        feature_selection=selection,
    )
    counts = counters(monkeypatch)
    result = assess(args)
    assert result['valid']
    assert counts['get'] == [source]


def test_storage_get_reads_the_local_dataset_row_once(source, monkeypatch):
    statements = []
    original = storage.sqlite_connection

    @contextmanager
    def traced(path):
        with original(path) as connection:
            connection.set_trace_callback(statements.append)
            yield connection

    monkeypatch.setattr(storage, 'sqlite_connection', traced)
    storage.get(source)
    catalog_reads = [sql for sql in statements if sql.upper().startswith('SELECT NAME,CREATED_AT,PROFILE_JSON,DEFINITION,CONTENT FROM DATASETS')]
    assert len(catalog_reads) == 1
    assert not any(sql.upper().startswith('SELECT DEFINITION, CONTENT FROM DATASETS') for sql in statements)


def test_storage_get_preserves_legacy_definition_migration(tmp_path, monkeypatch):
    from app import storage as store

    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    folder = store.catalog_path().parent / 'files'
    folder.mkdir(parents=True, exist_ok=True)
    source_id = 'legacy-row'
    with store.connect() as connection:
        connection.execute(
            'INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)',
            (source_id, 'legacy', 'now', 1, 1, b'legacy parquet payload', None,
             '{"rows":1,"columns":[{"name":"x","dtype":"INTEGER","numeric":true}],"summary":[],"preview":[]}'),
        )
    result = store.get(source_id)
    assert result['kind'] == 'file'
    assert (folder / f'{source_id}.parquet').read_bytes() == b'legacy parquet payload'
    with store.connect() as connection:
        row = connection.execute('SELECT content,definition FROM datasets WHERE id=?', (source_id,)).fetchone()
    assert row[0] == b'' and 'legacy-row.parquet' in row[1]
