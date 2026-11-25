"""Shared use-case contracts at HTTP admission and worker execution boundaries."""
import json
import os
import subprocess
import sys

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app import accounts, storage
from app.bootstrap.application import create_app
from app.cluster import operations
from app.features.datasets import api, service
from app.query_models import TableQuery


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.db')
    return storage.save('service facts', pd.DataFrame({'group': ['a', 'b', 'a'], 'value': [3, 8, 1]}))['id']


def test_http_and_worker_query_keep_rows_basis_and_version_scope(dataset, monkeypatch):
    spec = TableQuery(columns=['value'], table_filters=[{'column': 'group', 'operator': 'eq', 'value': 'a'}], sort={'column': 'value', 'direction': 'desc'})
    with TestClient(create_app()) as client:
        response = client.post(f'/api/datasets/{dataset}/query', json=spec.model_dump())
    assert response.status_code == 200
    direct = response.json()
    original = service.query
    scopes = []

    def query(identifier, request):
        scopes.append(dict(storage._pins.get()))
        return original(identifier, request)

    monkeypatch.setattr(service, 'query', query)
    result = operations.execute('query', {'identifier': dataset, 'spec': spec.model_dump(), '_dataset_pins': {'logical': dataset}})
    assert set(result) == {'value'}
    for key in ['rows', 'columns', 'total_rows', 'row_order', 'engine']:
        assert result['value'][key] == direct[key]
    assert direct['rows'] == [{'value': 3}, {'value': 1}]
    assert direct['basis'] and result['value']['basis']
    assert scopes == [{'logical': dataset}]
    assert storage._pins.get() is None


def test_admission_rechecks_access_before_submitting_and_preserves_key(dataset, monkeypatch):
    monkeypatch.setattr(api, 'enabled', lambda: True)
    calls = []

    def enqueue(kind, payload, key):
        calls.append((kind, payload, key))
        return JSONResponse({'id': 'queued-job', 'status': 'queued'}, status_code=202)

    monkeypatch.setattr(api, 'enqueue', enqueue)
    spec = TableQuery(columns=['value'])
    response = api.query_dataset(dataset, spec, 'stable-request')
    assert response.status_code == 202
    assert json.loads(response.body)['id'] == 'queued-job'
    assert calls == [('query', {'identifier': dataset, 'spec': spec.model_dump()}, 'stable-request')]

    def deny(_):
        raise HTTPException(403, 'revoked')

    monkeypatch.setattr(service, 'check_read_access', deny)
    with pytest.raises(HTTPException) as exc:
        api.query_dataset(dataset, spec, 'another-request')
    assert exc.value.status_code == 403
    assert len(calls) == 1


def test_worker_rechecks_active_account_before_use_case(dataset, monkeypatch):
    def deny():
        raise HTTPException(403, 'suspended')

    monkeypatch.setattr(accounts, 'assert_active', deny)
    monkeypatch.setattr(service, 'query', lambda *args: pytest.fail('Suspended account reached computation'))
    with pytest.raises(HTTPException) as exc:
        operations.execute('query', {'identifier': dataset, 'spec': {}, '_dataset_pins': {'logical': dataset}})
    assert exc.value.status_code == 403
    assert storage._pins.get() is None


def test_public_definition_never_exposes_storage_locations(monkeypatch):
    monkeypatch.setattr(storage, 'definition', lambda _: {'kind': 'file', 'path': '/secret', 'object': 'private', 'objects': ['private'], 'external_files': ['private']})
    assert service.public_definition('dataset') == {'kind': 'file'}


def test_worker_demo_does_not_construct_http_application(tmp_path):
    code = '''
import sys
from app.cluster.operations import execute
from app.features.datasets.service import get
result = execute('demo', {})
assert get(result['dataset_id'])['rows'] == 240
assert 'app.main' not in sys.modules
assert 'app.bootstrap.application' not in sys.modules
'''
    result = subprocess.run([sys.executable, '-c', code], env={**os.environ, 'DATA_VIZ_MODE': 'local', 'DATA_VIZ_DATA_DIR': str(tmp_path), 'POLARS_MAX_THREADS': '2'}, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_demo_has_typed_time_axis(dataset):
    from app.charts import ChartConfig
    result=service.make_demo()
    date=next(c for c in result['columns'] if c['name']=='date')
    assert date['dtype'].startswith('TIMESTAMP')
    chart=service.chart(result['id'],ChartConfig(kind='line',x='date',y='revenue',time_unit='month'))
    assert chart['x_axis_type']=='time'
    assert len(chart['data'])==8
