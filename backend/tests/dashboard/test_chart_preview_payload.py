import json

import polars as pl
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app import execution, polars_charts, sql_charts, storage
from app.charts import ChartConfig, ChartRequest
from app.cluster import cache, operations
from app.features.datasets import api
from app.features.visualization import points


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('PRISM_POINT_CACHE_BYTES', str(2 ** 20))
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    pl.DataFrame({
        'x': range(60), 'y': range(60, 120),
        'g': ['a', 'b'] * 30, 'h': ['inner'] * 60,
    }).write_parquet(tmp_path / 'points.parquet')
    return storage.register('points', {'kind': 'file', 'path': 'points.parquet'})['id']


def client():
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app)


@pytest.mark.parametrize(('engine', 'selection_module', 'settings'), [
    ('polars', polars_charts, {}),
    ('duckdb', sql_charts, {}),
    ('polars', points, {'x_type': 'value'}),
])
def test_scatter_previews_keep_figure_and_use_separate_point_cache(source, monkeypatch, engine, selection_module, settings):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    path = f'/api/datasets/{source}/chart'
    config = {'kind': 'scatter', 'x': 'x', 'y': 'y', 'max_points': 40, **settings}
    with client() as http:
        normal_response = http.post(path, json=config)
        assert normal_response.status_code == 200, normal_response.text
        normal = normal_response.json()
        assert len(normal['selections']) == len(normal['data']) == 40

        def unexpected_selection(*args):
            pytest.fail('Compact scatter computed selection predicates')

        with monkeypatch.context() as patch:
            patch.setattr(selection_module, 'selection', unexpected_selection)
            preview_response = http.post(path, json={**config, 'preview_only': True})
            assert preview_response.status_code == 200, preview_response.text
            preview = preview_response.json()

        assert preview['basis']['conditions_token'] == normal['basis']['conditions_token']
        assert 'selections' not in preview
        runtime_fields = {'basis', 'measurements'}
        assert {k: v for k, v in preview.items() if k not in runtime_fields} == {
            k: v for k, v in normal.items() if k not in runtime_fields | {'selections'}
        }
        assert len(preview_response.content) < len(normal_response.content) / 2
        assert http.post(path, json=config).json()['selections'] == normal['selections']

    assert len(list((storage.catalog_path().parent / 'point-samples').glob('*.json'))) == 2


def test_preview_strips_hierarchy_selections_and_keeps_empty_result(source):
    normal = execution.chart(source, ChartConfig(kind='sunburst', y='y', dimensions=['g', 'h']))
    preview = execution.chart(source, ChartRequest(kind='sunburst', y='y', dimensions=['g', 'h'], preview_only=True))
    assert normal['data'][0]['children'][0]['linkedSelection']['conditions']
    assert 'linkedSelection' not in json.dumps(preview)
    assert 'selections' not in preview
    assert preview['data'][0]['children'][0]['value'] == normal['data'][0]['children'][0]['value']

    empty = execution.chart(source, ChartRequest(
        x='g', y='y', preview_only=True,
        cross_filters=[{'column': 'g', 'operator': 'in', 'values': ['missing']}],
    ))
    assert empty['empty'] and empty['data'] == []
    assert 'selections' not in empty


def test_cluster_preview_job_keeps_compact_worker_result_and_separate_cache_key(source, monkeypatch):
    monkeypatch.setattr(api, 'enabled', lambda: True)
    requests = []

    def enqueue(kind, payload, key):
        requests.append((kind, payload))
        return JSONResponse({'status': 'queued'}, status_code=202)

    monkeypatch.setattr(api, 'enqueue', enqueue)
    path = f'/api/datasets/{source}/chart'
    config = {'kind': 'qq', 'y': 'y', 'max_points': 10}
    with client() as http:
        assert http.post(path, json=config).status_code == 202
        assert http.post(path, json={**config, 'preview_only': True}).status_code == 202
    normal_request, preview_request = requests
    assert 'preview_only' not in normal_request[1]['spec']
    assert preview_request[1]['spec']['preview_only'] is True

    class Connection:
        def execute(self, *_):
            return self

        def fetchone(self):
            return {'definition': {'kind': 'file'}}

    monkeypatch.setenv('PRISM_QUERY_CACHE_SECONDS', '60')
    assert cache.fingerprint(Connection(), *normal_request) != cache.fingerprint(Connection(), *preview_request)
    normal = operations.execute(*normal_request)['value']
    preview = operations.execute(*preview_request)['value']
    assert len(normal['selections']) == 10
    assert 'selections' not in preview
    assert preview['data'] == normal['data']
