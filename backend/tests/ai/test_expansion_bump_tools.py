"""C06 ranking actions preserve explicit direction and aggregation on save."""
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_bump_apply_render_save_rank_direction(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'bump-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('rank source', pd.DataFrame({
            'period': [1, 1, 1, 2, 2, 2], 'entity': ['A', 'B', 'C'] * 2,
            'measure': [10., 10., 5., 5., 4., 3.]}))['id']
        config = {'kind': 'bump', 'x': 'period', 'group': 'entity', 'y': 'measure',
                  'aggregation': 'mean', 'rank_order': 'low', 'title': 'Rank trajectories'}
        proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Ranks',
                    'reason': 'Requested lower-value-first ranking', 'charts': [config]}
        monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('apply_visualization', proposal)]})
        reply = agent.chat({'message': 'Create this rank chart.', 'apply_changes': True,
                            'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
        assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
        chart = reply['proposals'][0]['charts'][0]
        result = client.post(f'/api/datasets/{dataset}/chart', json=chart)
        assert result.status_code == 200, result.text
        assert result.json()['bump']['rank_order'] == 'low'
        saved = client.put('/api/dashboards/bump-board', json={'name': 'Ranks', 'widgets': [
            {'id': 'ranks', 'datasetId': dataset, 'config': chart}]})
        assert saved.status_code == 200, saved.text
        restored = next(board for board in client.get('/api/dashboards').json() if board['id'] == 'bump-board')
        assert restored['widgets'][0]['config']['rank_order'] == 'low'
        assert restored['widgets'][0]['config']['aggregation'] == 'mean'
