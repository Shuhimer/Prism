"""C03 full contingency accessibility and shared native intersection filters."""
import json
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import storage
from app.cluster import shared_boards as shared
from app.main import app


@pytest.fixture
def mosaic_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'mosaic-public.sqlite3')
    with TestClient(app) as client:
        yield client


def test_public_mosaic_preserves_all_400_cells_and_zero_intersections(mosaic_client):
    client = mosaic_client
    dataset = storage.save('private categorical population', pd.DataFrame({
        'first': [f'A{i:02}' for i in range(20)],
        'second': [f'B{i:02}' for i in range(20)],
    }))['id']
    config = {'kind': 'mosaic', 'x': 'first', 'group': 'second'}
    response = client.post(f'/api/datasets/{dataset}/chart', json=config)
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result['data']) == len(result['selections']) == 400
    assert sum(row['count'] == 0 for row in result['data']) == 380
    assert sum(row['count'] for row in result['data']) == 20
    for row in result['data']:
        assert (row['x1'] - row['x0']) * (row['y1'] - row['y0']) == pytest.approx(row['count'] / 20)
    zero_index = next(i for i, row in enumerate(result['data']) if row['count'] == 0)
    zero = result['selections'][zero_index]['conditions']
    assert len(zero) == 2 and {c['column'] for c in zero} == {'first', 'second'}
    filtered = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'cross_filters': zero})
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()['source_rows'] == 0
    result['provenance'] = {'dataset_id': dataset, 'source': 'private storage path'}
    job = {'id': 'mosaic', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
           'updated_at': '', 'error': None, 'result': {'value': result}}
    public = shared.scoped_job(job, 'grant')['result']['value']
    assert public['mosaic'] == result['mosaic'] and len(public['data']) == 400
    assert dataset not in json.dumps(public)


def test_shared_mosaic_handler_uses_only_two_native_category_roles(monkeypatch):
    config = {'kind': 'mosaic', 'x': 'first', 'group': 'second'}
    widget = {'id': 'mosaic', 'datasetId': 'data', 'config': config}
    board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source', 'revision': 1}
    columns = {'first': 'HUGEINT', 'second': 'VARCHAR', 'secret': 'DOUBLE'}
    assert shared.selectable_columns(board['widgets'], 'data', columns) == {
        'first': {'in'}, 'second': {'in'}}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared, 'board_selection_columns', lambda *args:
                        shared.selectable_columns(board['widgets'], 'data', columns))
    submitted = []
    def submit(kind, payload, **kwargs):
        submitted.append(payload)
        raise RuntimeError('accepted native intersection')
    monkeypatch.setattr(shared.repository, 'submit', submit)
    for condition in [
        {'column': 'secret', 'operator': 'in', 'values': ['x']},
        {'column': 'first', 'operator': 'range', 'lower': 0, 'upper': 1},
    ]:
        with pytest.raises(HTTPException) as error:
            shared.chart('grant', 'mosaic', shared.ChartBody(cross_filters=[condition]))
        assert error.value.status_code == 422 and not submitted
    conditions = [{'column': 'first', 'operator': 'in', 'values': ['9007199254740993']},
                  {'column': 'second', 'operator': 'in', 'values': ['quoted " state']}]
    with pytest.raises(RuntimeError, match='accepted native intersection'):
        shared.chart('grant', 'mosaic', shared.ChartBody(cross_filters=conditions))
    spec = submitted[0]['spec']
    assert spec['x'] == 'first' and spec['group'] == 'second' and spec['y'] == ''
    assert [condition['values'] for condition in spec['cross_filters']] == [
        ['9007199254740993'], ['quoted " state']]
