"""C06 full participants, competition ties, gaps and native intersection grants."""
import json
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import storage
from app.cluster import shared_boards as shared
from app.main import app


def test_actual_bump_full_rank_ties_gaps_replay_and_public_receipt(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'bump-shared.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('rank population', pd.DataFrame({
            'period': [1, 1, 1, 1, 2, 2, 2, 3, 3, 3],
            'entity': ['A', 'A', 'B', 'C', 'A', 'B', 'C', 'A', 'B', 'C'],
            'measure': [5., 15., 10., 5., 5., 5., None, 9., 3., 7.]}))['id']
        config = {'kind': 'bump', 'x': 'period', 'group': 'entity', 'y': 'measure',
                  'aggregation': 'mean', 'rank_order': 'high'}
        response = client.post(f'/api/datasets/{dataset}/chart', json=config)
        assert response.status_code == 200, response.text
        result = response.json()
        first = {row['entity_value']: row for row in result['data'] if float(row['original_x']) == 1}
        assert [first[name]['rank'] for name in ('A', 'B', 'C')] == [1, 1, 3]
        assert first['A']['count'] == 2 and first['A']['value'] == 10
        assert first['A']['participant_count'] == 3 and first['A']['tie_count'] == 2
        missing = next(row for row in result['data'] if float(row['original_x']) == 2 and row['entity_value'] == 'C')
        assert missing['rank'] is None and missing['missing'] is True and missing['source_count'] == 1
        low = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'rank_order': 'low'})
        assert low.status_code == 200, low.text
        low_first = {row['entity_value']: row for row in low.json()['data'] if float(row['original_x']) == 1}
        assert [low_first[name]['rank'] for name in ('A', 'B', 'C')] == [2, 2, 1]
        for row, choice in zip(result['data'], result['selections']):
            assert {condition['column'] for condition in choice['conditions']} == {'period', 'entity'}
            if row['source_count']:
                replay = client.post(f'/api/datasets/{dataset}/chart', json={
                    'kind': 'bar', 'x': 'period', 'y': 'measure', 'aggregation': 'count',
                    'cross_filters': choice['conditions']})
                assert replay.status_code == 200, replay.text
                assert replay.json()['source_rows'] == row['source_count']
        assert result['bump']['rank_brush'] is False
        result['provenance'] = {'dataset_id': dataset}
        job = {'id': 'bump', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
               'updated_at': '', 'error': None, 'result': {'value': result}}
        public = shared.scoped_job(job, 'grant')['result']['value']
        assert public['bump'] == result['bump'] and dataset not in json.dumps(public)


def test_shared_bump_rejects_measure_and_rank_filters(monkeypatch):
    widget = {'id': 'ranks', 'datasetId': 'data', 'config': {
        'kind': 'bump', 'x': 'period', 'group': 'entity', 'y': 'measure'}}
    saved_filter = {'column': 'measure', 'operator': 'range', 'lower': 10, 'upper': 100}
    widget['config']['cross_filters'] = [saved_filter]
    board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source', 'revision': 1}
    columns = {'period': 'BIGINT', 'entity': 'VARCHAR', 'measure': 'DOUBLE', 'rank': 'BIGINT'}
    assert shared.selectable_columns(board['widgets'], 'data', columns) == {'period': {'range'}, 'entity': {'in'}}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared, 'board_selection_columns', lambda *args:
                        shared.selectable_columns(board['widgets'], 'data', columns))
    submitted = []
    def submit(kind, payload, **kwargs):
        submitted.append(payload)
        raise RuntimeError('native period/entity accepted')
    monkeypatch.setattr(shared.repository, 'submit', submit)
    for name in ('measure', 'rank'):
        with pytest.raises(HTTPException) as error:
            shared.chart('grant', 'ranks', shared.ChartBody(cross_filters=[{
                'column': name, 'operator': 'range', 'lower': 0, 'upper': 2}]))
        assert error.value.status_code == 422 and not submitted
    with pytest.raises(RuntimeError, match='native period/entity accepted'):
        shared.chart('grant', 'ranks', shared.ChartBody(cross_filters=[
            {'column': 'period', 'operator': 'range', 'lower': 1, 'upper': 1},
            {'column': 'entity', 'operator': 'in', 'values': ['A']}]))
    assert submitted[0]['spec']['rank_order'] == 'high'
    filters = submitted[0]['spec']['cross_filters']
    assert [(item['column'], item['operator']) for item in filters] == [('measure', 'range'), ('period', 'range'), ('entity', 'in')]
    assert filters[0]['lower'] == 10 and filters[0]['upper'] == 100
