"""C10 actual QQ apply/save keeps source ranks independent of display thinning."""
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_qq_apply_save_full_ranks_tail_thinning_and_roles(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'qq-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('full quantile populations', pd.DataFrame({
            'measure': list(range(3000)) + list(range(1000, 4000)), 'category': ['A'] * 3000 + ['B'] * 3000}))['id']
        config = {'kind': 'qq', 'y': 'measure', 'group': 'category', 'max_points': 20, 'title': 'Normal comparison'}
        proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Normal comparison',
                    'reason': 'Requested original-measurement normal quantile comparison', 'charts': [config]}
        monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('apply_visualization', proposal)]})
        reply = agent.chat({'message': 'Create this grouped normal QQ chart.', 'apply_changes': True,
                            'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
        assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
        chart = reply['proposals'][0]['charts'][0]
        rendered = client.post(f'/api/datasets/{dataset}/chart', json=chart)
        assert rendered.status_code == 200, rendered.text
        value = rendered.json()
        assert value['qq']['source_rows'] == value['qq']['valid_rows'] == 6000
        assert value['qq']['displayed_rows'] == len(value['data']) == 20 and value['qq']['thinned']
        assert not value['qq']['derived_brush'] and 'Hazen' in value['qq']['plotting_positions']
        assert 'type-7' in value['qq']['reference_line'] and 'spill' in value['note']
        for group in ('A', 'B'):
            rows = [row for row in value['data'] if row['group'] == group]
            assert {1, 3000} <= {row['rank'] for row in rows}
            assert all(row['group_n'] == 3000 for row in rows)
        saved = client.put('/api/dashboards/qq-board', json={'name': 'Normal comparison', 'widgets': [
            {'id': 'qq', 'datasetId': dataset, 'config': chart}]})
        assert saved.status_code == 200, saved.text
        restored = next(board for board in client.get('/api/dashboards').json() if board['id'] == 'qq-board')
        assert restored['widgets'][0]['config']['y'] == 'measure' and not restored['widgets'][0]['config']['x']
