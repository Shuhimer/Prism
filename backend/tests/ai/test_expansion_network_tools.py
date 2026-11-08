"""C09 purpose-labelled network roles through actual assistant apply/save."""
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_network_apply_render_save_count_default_and_weighted(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'network-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('cyclic relationships', pd.DataFrame({
            'origin': ['A', 'A', 'B', 'A'], 'destination': ['A', 'B', 'A', 'B'], 'weight': [0., 2., 4., 3.]}))['id']
        for weighted in (False, True):
            config = {'kind': 'network', 'x': 'origin', 'group': 'destination', 'title': 'Directed relationships'}
            if weighted:config['y'] = 'weight'
            proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Relationships',
                        'reason': 'Requested cyclic relationships', 'charts': [config]}
            monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('apply_visualization', proposal)]})
            reply = agent.chat({'message': 'Create this directed relationship network.', 'apply_changes': True,
                                'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
            assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
            chart = reply['proposals'][0]['charts'][0]
            rendered = client.post(f'/api/datasets/{dataset}/chart', json=chart)
            assert rendered.status_code == 200, rendered.text
            value = rendered.json()
            assert value['network']['aggregation'] == ('sum' if weighted else 'count')
            assert value['network']['node_count'] == 2 and value['network']['edge_count'] == 3
            assert value['network']['node_interaction'] == 'information_only' and not value['network']['brush']
            loop = next(edge for edge in value['edges'] if edge['self_loop'])
            assert loop['value'] == (0 if weighted else 1)
            board_id = f'network-board-{weighted}'
            saved = client.put('/api/dashboards/' + board_id, json={'name': 'Relationships', 'widgets': [
                {'id': 'network', 'datasetId': dataset, 'config': chart}]})
            assert saved.status_code == 200, saved.text
            restored = next(board for board in client.get('/api/dashboards').json() if board['id'] == board_id)
            assert restored['widgets'][0]['config']['group'] == 'destination'
