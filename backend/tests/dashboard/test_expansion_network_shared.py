"""C09 edge-only grants and typed zero aliases replay into real table filters."""
import json
from contextlib import nullcontext

import pandas as pd
from fastapi.testclient import TestClient

from app import execution, storage
from app.cluster import shared_boards as shared
from app.main import app
from app.query_models import TableQuery


def test_network_typed_float_zero_edges_shared_table_replay_and_no_weight_permission(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'network-zero.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('typed relationships', pd.DataFrame({
            'origin': [-0., 0., 1.], 'destination': ['zero', 'zero', '1'], 'weight': [0., 0., 2.]}))['id']
        config = {'kind': 'network', 'x': 'origin', 'group': 'destination', 'y': 'weight'}
        rendered = client.post(f'/api/datasets/{dataset}/chart', json=config)
        assert rendered.status_code == 200, rendered.text
        result = rendered.json()
        assert result['network']['node_count'] == 4 and result['network']['edge_count'] == 2
        index = next(i for i, edge in enumerate(result['data']) if edge['count'] == 2)
        conditions = result['selections'][index]['conditions']
        assert {condition['column'] for condition in conditions} == {'origin', 'destination'}
        assert all(condition['operator'] == 'in' for condition in conditions)
        chart = {'id': 'network', 'datasetId': dataset, 'config': config}
        columns = {column['name']: column['dtype'] for column in storage.get(dataset)['columns']}
        roles = shared.selectable_columns([chart], dataset, columns)
        assert roles == {'origin': {'in'}, 'destination': {'in'}}
        rows = {'id': 'rows', 'kind': 'table', 'datasetId': dataset, 'tableColumns': ['origin', 'destination']}
        board = {'grant_id': 'grant', 'widgets': [chart, rows], 'owner_subject': 'local', 'workspace': 'local', 'revision': 1}
        class Connection:
            def execute(self, *args, **kwargs):return None
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(Connection()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared, 'board_selection_columns', lambda *args: roles)
        calls = []
        def query(kind, payload, **kwargs):
            calls.append(payload)
            assert kind == 'query'
            value = execution.query(payload['identifier'], TableQuery(**payload['spec']))
            return {'id': 'edge-table', 'kind': kind, 'status': 'succeeded', 'created_at': '',
                    'updated_at': '', 'error': None, 'result': {'value': value}}
        monkeypatch.setattr(shared.repository, 'submit', query)
        replay = client.post('/api/shared-dashboards/grant/widgets/rows/table', json={'filters': conditions})
        assert replay.status_code == 202 and len(replay.json()['result']['value']['rows']) == 2, replay.text
        denied = client.post('/api/shared-dashboards/grant/widgets/rows/table', json={'filters': [
            {'column': 'weight', 'operator': 'range', 'lower': 0, 'upper': 3}]})
        assert denied.status_code == 422 and len(calls) == 1
        result['provenance'] = {'source_id': dataset}
        public = shared.scoped_job({'id': 'network', 'kind': 'chart', 'status': 'succeeded',
            'created_at': '', 'updated_at': '', 'error': None, 'result': {'value': result}}, 'grant')['result']['value']
        assert public['network'] == result['network'] and dataset not in json.dumps(public)
