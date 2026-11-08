"""C05 full agreement moments are independent of bounded point display."""
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import storage
from app.cluster import shared_boards as shared
from app.main import app


@pytest.fixture
def agreement_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'agreement-shared.sqlite3')
    with TestClient(app) as client:
        yield client


def test_full_moments_default_5000_display_and_explicit_full_cap(agreement_client):
    client = agreement_client
    first = np.arange(20100, dtype=float)
    dataset = storage.save('large paired population', pd.DataFrame({'first': first, 'second': first + 1}))['id']
    config = {'kind': 'bland_altman', 'x': 'first', 'y': 'second'}
    response = client.post(f'/api/datasets/{dataset}/chart', json=config)
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result['data']) == 5000 and result['agreement']['valid_rows'] == 20100
    assert result['agreement']['bias'] == pytest.approx(1)
    assert result['agreement']['sd'] == pytest.approx(0)
    few = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'max_points': 5})
    assert few.status_code == 200 and len(few.json()['data']) == 5, few.text
    for key in ('valid_rows', 'bias', 'sd', 'lower', 'upper', 'numeric_statuses'):
        assert few.json()['agreement'][key] == result['agreement'][key]
    all_pairs = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'point_mode': 'full'})
    assert all_pairs.status_code == 422 and '20000' in all_pairs.text


def test_native_pair_duplicate_replay_and_public_unit_metadata(agreement_client):
    client = agreement_client
    dataset = storage.save('duplicated matched values', pd.DataFrame({
        'first': [1., 1., 2.], 'second': [2., 2., 4.]}))['id']
    config = {'kind': 'bland_altman', 'x': 'first', 'y': 'second', 'point_mode': 'full'}
    response = client.post(f'/api/datasets/{dataset}/chart', json=config)
    assert response.status_code == 200, response.text
    result = response.json()
    index = next(i for i, row in enumerate(result['data']) if row['a'] == 1 and row['b'] == 2)
    conditions = result['selections'][index]['conditions']
    assert len(conditions) == 2 and {condition['column'] for condition in conditions} == {'first', 'second'}
    selected = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'cross_filters': conditions})
    assert selected.status_code == 200 and selected.json()['source_rows'] == 2, selected.text
    assert result['agreement']['derived_brush'] is False
    result['provenance'] = {'dataset_id': dataset}
    job = {'id': 'agreement', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
           'updated_at': '', 'error': None, 'result': {'value': result}}
    public = shared.scoped_job(job, 'grant')['result']['value']
    assert public['agreement'] == result['agreement'] and dataset not in json.dumps(public)


def test_shared_agreement_rejects_derived_axes_but_accepts_original_pair(monkeypatch):
    widget = {'id': 'agreement', 'datasetId': 'data', 'config': {
        'kind': 'bland_altman', 'x': 'first', 'y': 'second'}}
    board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source', 'revision': 1}
    columns = {'first': 'DOUBLE', 'second': 'DOUBLE', 'mean': 'DOUBLE', 'difference': 'DOUBLE'}
    assert shared.selectable_columns(board['widgets'], 'data', columns) == {'first': {'range'}, 'second': {'range'}}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared, 'board_selection_columns', lambda *args:
                        shared.selectable_columns(board['widgets'], 'data', columns))
    submissions = []
    def submit(kind, payload, **kwargs):
        submissions.append(payload)
        raise RuntimeError('native pair accepted')
    monkeypatch.setattr(shared.repository, 'submit', submit)
    for name in ('mean', 'difference'):
        with pytest.raises(HTTPException) as error:
            shared.chart('grant', 'agreement', shared.ChartBody(cross_filters=[{
                'column': name, 'operator': 'range', 'lower': 0, 'upper': 1}]))
        assert error.value.status_code == 422 and not submissions
    pair = [{'column': 'first', 'operator': 'range', 'lower': 1, 'upper': 1},
            {'column': 'second', 'operator': 'range', 'lower': 2, 'upper': 2}]
    with pytest.raises(RuntimeError, match='native pair accepted'):
        shared.chart('grant', 'agreement', shared.ChartBody(cross_filters=pair))
    assert submissions[0]['spec']['cross_filters'][0]['column'] == 'first'
