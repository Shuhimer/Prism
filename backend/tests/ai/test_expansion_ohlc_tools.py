"""C04 five-role time chart actions preserve supplied candle semantics."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


def test_actual_assistant_ohlc_five_roles_render_save_restore(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ohlc-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('supplied candle source', pd.DataFrame({
            'time': pd.date_range('2025-01-01', periods=5, tz='UTC'),
            'open': [1., 2., 3., 4., 5.], 'close': [1.5, 1.5, 3., 4.5, 4.5],
            'low': [0., 1., 2., 3., 4.], 'high': [2., 3., 4., 5., 6.],
        }))['id']
        config = {'kind': 'candlestick', 'x': 'time', 'y': 'open', 'secondary_y': 'close',
                  'lower': 'low', 'upper': 'high', 'max_points': 3, 'title': 'Supplied OHLC'}
        proposal = {'type': 'update_chart', 'dataset_id': dataset, 'title': 'Supplied OHLC',
                    'reason': 'Requested supplied candles', 'charts': [config]}
        def provider(messages, tools, deadline):
            return {'tool_calls': [tool('apply_visualization', proposal)]}
        monkeypatch.setattr(agent, 'provider', provider)
        reply = agent.chat({'message': 'Create this supplied OHLC chart.', 'apply_changes': True,
                            'context': {'page': 'builder', 'dataset_id': dataset, 'chart': config}})
        assert len(reply['proposals']) == 1 and reply['proposals'][0]['execution'] == 'apply'
        chart = reply['proposals'][0]['charts'][0]
        assert [chart[k] for k in ('x', 'y', 'secondary_y', 'lower', 'upper')] == [
            'time', 'open', 'close', 'low', 'high']
        rendered = client.post(f'/api/datasets/{dataset}/chart', json=chart)
        assert rendered.status_code == 200, rendered.text
        assert len(rendered.json()['data']) == 3
        assert rendered.json()['ohlc']['older_valid_rows'] == 2
        widget = {'id': 'candles', 'datasetId': dataset, 'config': chart}
        saved = client.put('/api/dashboards/ohlc-board', json={'name': 'Candles', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        restored = next(b for b in client.get('/api/dashboards').json() if b['id'] == 'ohlc-board')
        assert restored['widgets'][0]['config'] == chart
