"""C08 interval selectors preserve native nanoseconds and duplicate identities."""
import json
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import storage
from app.cluster import shared_boards as shared
from app.main import app


def test_native_gantt_nanosecond_duplicates_milestone_and_public_artifact(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'gantt-ns.sqlite3')
    origin = pd.Timestamp('2025-01-01')
    with TestClient(app) as client:
        dataset = storage.save('native task identities', pd.DataFrame({
            'start': [origin + pd.Timedelta(i, unit='ns') for i in (1, 1, 2, 20)],
            'end': [origin + pd.Timedelta(i, unit='ns') for i in (10, 10, 11, 20)],
            'task': ['same', 'same', 'same', 'milestone'], 'resource': ['R', 'R', 'R', None]}))['id']
        config = {'kind': 'gantt', 'x': 'start', 'y': 'end', 'group': 'task', 'resource': 'resource'}
        response = client.post(f'/api/datasets/{dataset}/chart', json=config)
        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result['data']) == 4 and len({row['lane'] for row in result['data']}) == 4
        assert sum(row['milestone'] for row in result['data']) == 1
        assert all(row['coordinate_collapsed'] for row in result['data'] if not row['milestone'])
        index = next(i for i, row in enumerate(result['data']) if row['task_value'] == 'same' and row['start_native'].endswith('000000001'))
        conditions = result['selections'][index]['conditions']
        assert {condition['column'] for condition in conditions} == {'start', 'end', 'task', 'resource'}
        assert all(condition['operator'] == 'in' for condition in conditions)
        filtered = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'cross_filters': conditions})
        assert filtered.status_code == 200 and filtered.json()['source_rows'] == 2, filtered.text
        assert len(filtered.json()['data']) == 2
        result['provenance'] = {'dataset_id': dataset}
        job = {'id': 'gantt', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
               'updated_at': '', 'error': None, 'result': {'value': result}}
        public = shared.scoped_job(job, 'grant')['result']['value']
        assert public['gantt'] == result['gantt'] and dataset not in json.dumps(public)
        # Replay the emitted native tuple through a real shared table query,
        # including the Polars path, rather than checking only Gantt-to-Gantt.
        from app import execution
        from app.query_models import TableQuery
        widgets = [{'id': 'intervals', 'datasetId': dataset, 'config': config},
                   {'id': 'rows', 'kind': 'table', 'datasetId': dataset,
                    'tableColumns': ['start', 'end', 'task', 'resource']}]
        board = {'grant_id': 'grant', 'widgets': widgets, 'owner_subject': 'local',
                 'workspace': 'local', 'revision': 1}
        class Connection:
            def execute(self, *args, **kwargs):return None
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(Connection()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared, 'board_selection_columns', lambda *args: {
            name: {'in'} for name in ('start', 'end', 'task', 'resource')})
        def execute_query(kind, payload, **kwargs):
            assert kind == 'query'
            value = execution.query(payload['identifier'], TableQuery(**payload['spec']))
            return {**job, 'id': 'native-table', 'kind': kind, 'result': {'value': value}}
        monkeypatch.setattr(shared.repository, 'submit', execute_query)
        for selected, expected in ((conditions, 2), (result['selections'][next(
                i for i, row in enumerate(result['data']) if row['start_native'].endswith('000000002'))]['conditions'], 1)):
            replay = client.post('/api/shared-dashboards/grant/widgets/rows/table', json={'filters': selected})
            assert replay.status_code == 202, replay.text
            assert len(replay.json()['result']['value']['rows']) == expected, replay.text


def test_shared_gantt_membership_grants_reject_float_overlap_ranges(monkeypatch):
    widget = {'id': 'tasks', 'datasetId': 'data', 'config': {
        'kind': 'gantt', 'x': 'start', 'y': 'end', 'group': 'task', 'resource': 'resource'}}
    board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source', 'revision': 1}
    columns = {'start': 'TIMESTAMP_NS', 'end': 'TIMESTAMP_NS', 'task': 'VARCHAR', 'resource': 'VARCHAR'}
    roles = shared.selectable_columns(board['widgets'], 'data', columns)
    assert roles == {name: {'in'} for name in columns}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared, 'board_selection_columns', lambda *args: roles)
    submissions = []
    def submit(kind, payload, **kwargs):
        submissions.append(payload)
        raise RuntimeError('native task tuple accepted')
    monkeypatch.setattr(shared.repository, 'submit', submit)
    with pytest.raises(HTTPException) as denied:
        shared.chart('grant', 'tasks', shared.ChartBody(cross_filters=[{
            'column': 'start', 'operator': 'range', 'lower': 0, 'upper': 1}]))
    assert denied.value.status_code == 422 and not submissions
    with pytest.raises(RuntimeError, match='native task tuple accepted'):
        shared.chart('grant', 'tasks', shared.ChartBody(cross_filters=[
            {'column': 'start', 'operator': 'in', 'values': ['2025-01-01 00:00:00.000000001']},
            {'column': 'end', 'operator': 'in', 'values': ['2025-01-01 00:00:00.000000010']},
            {'column': 'task', 'operator': 'in', 'values': ['same']},
            {'column': 'resource', 'operator': 'in', 'values': ['R']}]))
    assert submissions[0]['spec']['cross_filters'][0]['values'][0].endswith('000000001')


def test_gantt_rejects_full_source_above_cap_without_hidden_latest(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'gantt-cap.sqlite3')
    with TestClient(app) as client:
        starts = pd.date_range('2025-01-01', periods=2001, freq='h')
        dataset = storage.save('many tasks', pd.DataFrame({
            'start': starts, 'end': starts + pd.Timedelta(minutes=30), 'task': [f'Task{i}' for i in range(2001)]}))['id']
        result = client.post(f'/api/datasets/{dataset}/chart', json={'kind': 'gantt', 'x': 'start', 'y': 'end', 'group': 'task'})
        assert result.status_code == 422 and '2000' in result.text, result.text
