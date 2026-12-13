"""Local chart and analysis operations share a scoped catalog read snapshot."""
import polars as pl
import pytest

from app import execution, sql_analysis, storage
from app.analysis import AnalysisConfig
from app.charts import ChartConfig
from app.infrastructure.persistence import sqlite
from app.query_models import CrossFilter


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'duckdb')
    path = tmp_path / 'data.parquet'
    pl.DataFrame({
        'x': [float(i % 10) for i in range(1000)],
        'y': [float(i * i % 997) for i in range(1000)],
        'g': ['a' if i % 2 else 'b' for i in range(1000)],
    }).write_parquet(path)
    return storage.register('source', {'kind': 'file', 'path': 'data.parquet'})['id']


def measured_call(monkeypatch, call):
    gets = []
    connects = []
    original_get = storage.get
    original_connect = sqlite.sqlite3.connect

    def counted_get(identifier, **options):
        gets.append(identifier)
        return original_get(identifier, **options)

    def counted_connect(*args, **kwargs):
        connects.append(args[0] if args else kwargs.get('database'))
        return original_connect(*args, **kwargs)

    monkeypatch.setattr(storage, 'get', counted_get)
    monkeypatch.setattr(sqlite.sqlite3, 'connect', counted_connect)
    result = call()
    assert len(gets) == 1
    assert len(connects) == 1
    return result


@pytest.mark.parametrize('kind,config', [
    ('histogram', ChartConfig(kind='histogram', y='y')),
    ('box', ChartConfig(kind='box', x='g', y='y', x_type='category')),
    ('line', ChartConfig(kind='line', x='x', y='y', x_type='value')),
    ('heatmap', ChartConfig(kind='heatmap', dimensions=['x', 'y'])),
])
def test_extended_chart_kinds_use_one_catalog_read_and_connection(source, monkeypatch, kind, config):
    result = measured_call(monkeypatch, lambda: execution.chart(source, config))
    assert result['kind'] == kind
    assert result['source_rows'] == 1000


@pytest.mark.parametrize('config', [
    AnalysisConfig(method='descriptive', features=['x', 'y']),
    AnalysisConfig(method='normality', features=['x', 'y']),
    AnalysisConfig(method='regression', features=['x'], target='y', persist_model=False,
                   execution_mode='exact'),
])
def test_analysis_methods_use_one_catalog_read_and_connection(source, monkeypatch, config):
    result = measured_call(monkeypatch, lambda: sql_analysis.run(source, config))
    assert result['method'] == config.method


def test_filtered_analysis_uses_one_catalog_read_and_connection(source, monkeypatch):
    config = AnalysisConfig(method='descriptive', features=['x'])
    result = measured_call(
        monkeypatch,
        lambda: sql_analysis.run(source, config, [CrossFilter(column='g', operator='in', values=['a'])]),
    )
    assert result['source_rows'] == 500


def test_nested_metadata_entries_share_one_profile(source, monkeypatch):
    @storage.metadata_entry
    def outer():
        return inner()

    @storage.metadata_entry
    def inner():
        return storage.metadata_profile(source)

    result = measured_call(monkeypatch, outer)
    assert result['id'] == source
