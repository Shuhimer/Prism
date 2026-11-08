"""C05 agreement actions preserve ordered original measurement roles."""
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_agreement_apply_render_save_without_derived_brush(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'agreement-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('matched measurements', pd.DataFrame({
            'first': [1., 2., 3., 4.], 'second': [2., 4., 3., 5.]}))['id']
        config = {'kind': 'bland_altman', 'x': 'first', 'y': 'second', 'title': 'Agreement'}
        proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Agreement',
                    'reason': 'Requested matched agreement', 'charts': [config]}
        monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('apply_visualization', proposal)]})
        reply = agent.chat({'message': 'Create this agreement chart.', 'apply_changes': True,
                            'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
        assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
        chart = reply['proposals'][0]['charts'][0]
        rendered = client.post(f'/api/datasets/{dataset}/chart', json=chart)
        assert rendered.status_code == 200, rendered.text
        assert rendered.json()['agreement']['difference_definition'] == 'B - A'
        assert rendered.json()['agreement']['derived_brush'] is False
        saved = client.put('/api/dashboards/agreement-board', json={'name': 'Agreement', 'widgets': [
            {'id': 'agreement', 'datasetId': dataset, 'config': chart}]})
        assert saved.status_code == 200, saved.text
        restored = next(b for b in client.get('/api/dashboards').json() if b['id'] == 'agreement-board')
        assert restored['widgets'][0]['config']['x'] == 'first'
        assert restored['widgets'][0]['config']['y'] == 'second'
