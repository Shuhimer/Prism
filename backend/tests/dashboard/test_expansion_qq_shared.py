"""C10 native QQ ties, NULL groups and forbidden theoretical-axis permissions."""
import json
from contextlib import nullcontext
from decimal import Decimal

import pandas as pd
from fastapi.testclient import TestClient

from app import execution, storage
from app.cluster import shared_boards as shared
from app.main import app
from app.query_models import TableQuery


def test_qq_native_decimal_ties_null_group_public_table_replay(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'qq-native.sqlite3')
    origin = 2 ** 60
    frame = pd.DataFrame({'measure': [Decimal(origin + i) for i in (0, 1, 1, 2, 8, 8, 8, 20)],
                          'category': [None] * 4 + ['NULL'] * 3 + ['singleton']})
    with TestClient(app) as client:
        dataset = storage.save('native ranked measurements', frame)['id']
        config = {'kind': 'qq', 'y': 'measure', 'group': 'category'}
        response = client.post(f'/api/datasets/{dataset}/chart', json=config)
        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result['data']) == 8 and result['qq']['valid_rows'] == 8
        assert {'regular', 'constant', 'singleton'} <= {group['status'] for group in result['qq']['groups']}
        index = next(i for i, row in enumerate(result['data']) if Decimal(row['observed_text']) == origin + 1)
        conditions = result['selections'][index]['conditions']
        assert all(condition['operator'] == 'in' for condition in conditions)
        assert next(condition for condition in conditions if condition['column'] == 'category')['values'] == [None]
        assert next(condition for condition in conditions if condition['column'] == 'measure')['values'] == [str(origin + 1)]
        assert result['data'][index]['tie_count'] == 2
        chart = {'id': 'qq', 'datasetId': dataset, 'config': config}
        columns = {column['name']: column['dtype'] for column in storage.get(dataset)['columns']}
        roles = shared.selectable_columns([chart], dataset, columns)
        assert roles == {'measure': {'in'}, 'category': {'in'}}
        rows = {'id': 'rows', 'kind': 'table', 'datasetId': dataset, 'tableColumns': ['measure', 'category']}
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
            return {'id': 'qq-table', 'kind': kind, 'status': 'succeeded', 'created_at': '',
                    'updated_at': '', 'error': None, 'result': {'value': value}}
        monkeypatch.setattr(shared.repository, 'submit', query)
        replay = client.post('/api/shared-dashboards/grant/widgets/rows/table', json={'filters': conditions})
        assert replay.status_code == 202 and len(replay.json()['result']['value']['rows']) == 2, replay.text
        denied = client.post('/api/shared-dashboards/grant/widgets/rows/table', json={'filters': [
            {'column': 'measure', 'operator': 'range', 'lower': -2, 'upper': 2}]})
        assert denied.status_code == 422 and len(calls) == 1
        result['provenance'] = {'source_id': dataset}
        public = shared.scoped_job({'id': 'qq', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
            'updated_at': '', 'error': None, 'result': {'value': result}}, 'grant')['result']['value']
        assert public['qq'] == result['qq'] and dataset not in json.dumps(public)
