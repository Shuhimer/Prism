"""C07 ACF actions share chronological scope but grant no lag selectors."""
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_acf_apply_save_and_regular_scope_matches_decomposition(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'acf-tools.sqlite3')
    values = [7., 9., 11., 13.] * 3
    values[0] = None
    with TestClient(app) as client:
        dataset = storage.save('calendar dependence source', pd.DataFrame({
            'time': pd.date_range('2024-01-01', periods=12, freq='MS', tz='America/New_York'), 'measure': values}))['id']
        config = {'kind': 'acf', 'x': 'time', 'y': 'measure', 'acf_lags': 40,
                  'series_scope': 'auto', 'series_window_rows': 8, 'series_grid': 'calendar',
                  'time_zone': 'America/New_York', 'title': 'Serial dependence'}
        proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Serial dependence',
                    'reason': 'Requested selected-window ACF', 'charts': [config]}
        monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('apply_visualization', proposal)]})
        reply = agent.chat({'message': 'Create this ACF chart.', 'apply_changes': True,
                            'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
        assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
        chart = reply['proposals'][0]['charts'][0]
        result = client.post(f'/api/datasets/{dataset}/chart', json=chart)
        assert result.status_code == 200, result.text
        acf = result.json()
        assert acf['selections'] == [] and acf['data'][0]['value'] == 1
        assert acf['acf']['requested_lags'] == 40 and acf['acf']['effective_lags'] == 7
        analysis = client.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'seasonal_decompose', 'features': ['measure'], 'order_column': 'time',
            'hyperparameters': {'seasonal_period': 4, 'series_window_rows': 8,
                'series_grid': 'calendar', 'series_time_zone': 'America/New_York'}})
        assert analysis.status_code == 200, analysis.text
        scope = analysis.json()['decomposition']['scope']
        for key in ('source_rows', 'selected_rows', 'older_rows', 'window_start', 'window_end', 'grid_applied', 'cadence', 'time_zone'):
            assert acf['acf']['cohort'][key] == scope[key]
        saved = client.put('/api/dashboards/acf-board', json={'name': 'ACF', 'widgets': [
            {'id': 'acf', 'datasetId': dataset, 'config': chart}]})
        assert saved.status_code == 200, saved.text
        restored = next(board for board in client.get('/api/dashboards').json() if board['id'] == 'acf-board')
        assert restored['widgets'][0]['config']['series_window_rows'] == 8
        assert restored['widgets'][0]['config']['acf_lags'] == 40
