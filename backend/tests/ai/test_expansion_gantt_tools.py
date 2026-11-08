"""C08 actual interval creation preserves typed endpoints and resource roles."""
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_gantt_apply_render_save_preserves_interval_roles(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'gantt-tools.sqlite3')
    with TestClient(app) as client:
        starts = pd.date_range('2025-01-01', periods=3, freq='h')
        dataset = storage.save('typed task intervals', pd.DataFrame({
            'start': starts, 'end': starts + pd.Timedelta(minutes=30),
            'task': ['same', 'same', 'other'], 'resource': ['R', 'R', 'S']}))['id']
        config = {'kind': 'gantt', 'x': 'start', 'y': 'end', 'group': 'task', 'resource': 'resource', 'title': 'Tasks'}
        proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Tasks',
                    'reason': 'Requested complete task intervals', 'charts': [config]}
        monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('apply_visualization', proposal)]})
        reply = agent.chat({'message': 'Create this task interval chart.', 'apply_changes': True,
                            'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
        assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
        chart = reply['proposals'][0]['charts'][0]
        rendered = client.post(f'/api/datasets/{dataset}/chart', json=chart)
        assert rendered.status_code == 200 and len(rendered.json()['data']) == 3, rendered.text
        saved = client.put('/api/dashboards/gantt-board', json={'name': 'Tasks', 'widgets': [
            {'id': 'tasks', 'datasetId': dataset, 'config': chart}]})
        assert saved.status_code == 200, saved.text
        restored = next(board for board in client.get('/api/dashboards').json() if board['id'] == 'gantt-board')
        assert restored['widgets'][0]['config']['resource'] == 'resource'
        assert restored['widgets'][0]['config']['x'] == 'start' and restored['widgets'][0]['config']['y'] == 'end'
