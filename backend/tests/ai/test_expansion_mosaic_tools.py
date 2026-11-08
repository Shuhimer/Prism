"""C03 mosaic assistant actions use two categorical roles without numeric Y."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, tool


@pytest.fixture
def mosaic_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'mosaic-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('categorical chart source', pd.DataFrame({
            'first': ['A', 'A', 'B', 'B'], 'second': ['x', 'y', 'x', 'x'],
        }))['id']
        yield client, dataset


@pytest.mark.parametrize('page', ['builder', 'dashboard'])
def test_assistant_apply_mosaic_and_save_native_role_config(mosaic_client, configured, monkeypatch, page):
    client, dataset = mosaic_client
    config = {'kind': 'mosaic', 'x': 'first', 'group': 'second', 'title': 'Joint population'}
    context = {'page': page, 'dataset_id': dataset}
    proposal = {'type': 'chart', 'dataset_id': dataset, 'title': 'Joint population',
                'reason': 'Requested two-category composition', 'charts': [config]}
    if page == 'builder':
        context['chart'] = config
        proposal['type'] = 'update_chart'
    else:
        initial = client.put('/api/dashboards/mosaic-board', json={'name': 'Mosaic report', 'widgets': []})
        assert initial.status_code == 200, initial.text
        board = initial.json()
        context.update(board_id='mosaic-board', board={
            'id': 'mosaic-board', 'name': board['name'], 'revision': board['revision'], 'widgets': []})
        proposal.update(type='update_dashboard', board_id='mosaic-board', revision=board['revision'])
    calls = []
    def provider(messages, tools, deadline):
        calls.append(1)
        assert any(t['function']['name'] == 'apply_visualization' for t in tools)
        return {'tool_calls': [tool('apply_visualization', proposal)]}
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat({'message': 'Create this mosaic chart using the selected source.',
                        'context': context, 'apply_changes': True})
    assert len(calls) == 1 and len(reply['proposals']) == 1
    action = reply['proposals'][0]
    assert action['execution'] == 'apply' and action['dataset_id'] == dataset
    chart = action['charts'][0]
    assert chart['kind'] == 'mosaic' and chart['x'] == 'first' and chart['group'] == 'second'
    assert chart['y'] == ''
    rendered = client.post(f'/api/datasets/{dataset}/chart', json=chart)
    assert rendered.status_code == 200, rendered.text
    assert rendered.json()['mosaic']['valid_rows'] == 4
    widget = {'id': 'mosaic', 'datasetId': dataset, 'config': chart}
    body = {'name': 'Mosaic report', 'widgets': [widget]}
    if page == 'dashboard':
        body['revision'] = action['revision']
    saved = client.put('/api/dashboards/mosaic-board', json=body)
    assert saved.status_code == 200, saved.text
    restored = next(b for b in client.get('/api/dashboards').json() if b['id'] == 'mosaic-board')
    assert restored['widgets'][0]['config']['x'] == 'first'
    assert restored['widgets'][0]['config']['group'] == 'second'
    assert restored['widgets'][0]['config']['y'] == ''
