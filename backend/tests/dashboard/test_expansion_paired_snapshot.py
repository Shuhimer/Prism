"""C02 saved/public paired outcomes and dumbbell selections retain their design."""
import copy
import json
import time
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import sql_analysis, storage
from app.cluster import shared_boards as shared
from app.main import app


@pytest.fixture
def paired_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'paired-snapshot.sqlite3')
    with TestClient(app) as client:
        yield client


def completed(client, submitted):
    assert submitted.status_code == 202, submitted.text
    identifier = submitted.json()['id']
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        response = client.get('/api/jobs/' + identifier)
        assert response.status_code == 200, response.text
        value = response.json()
        if value['status'] == 'succeeded':
            return value
        assert value['status'] not in {'failed', 'cancelled'}, value
        time.sleep(.05)
    pytest.fail('Local paired analysis did not finish within 15 seconds')


def test_public_saved_mcnemar_orientation_reversal_and_snapshot(paired_client, monkeypatch):
    client = paired_client
    dataset = storage.save('private paired outcomes', pd.DataFrame({
        'before': ['no'] * 5 + ['yes'] * 15 + ['third'],
        'after': ['no'] * 4 + ['yes'] + ['no'] * 9 + ['yes'] * 6 + [None],
    }))['id']
    config = {'method': 'mcnemar', 'features': ['before', 'after']}
    check = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config).json()
    token = next(level['token'] for level in check['category_levels'] if json.loads(level['token'])[1] == 'yes')
    config['positive_category'] = token
    job = completed(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config))
    original = copy.deepcopy(job['result']['analysis'])
    values = original['tables'][0]['rows'][0]
    assert values['N'] == 20 and values['b'] == 1 and values['c'] == 9
    assert values['proportion_difference'] == pytest.approx(-.4)
    assert values['p_value'] == pytest.approx(.021484375)
    reverse = client.post(f'/api/datasets/{dataset}/analysis', json={
        **config, 'features': ['after', 'before']})
    assert reverse.status_code == 200, reverse.text
    reverse_values = reverse.json()['tables'][0]['rows'][0]
    assert reverse_values['proportion_difference'] == pytest.approx(.4)
    assert reverse_values['p_value'] == pytest.approx(values['p_value'])
    def no_refit(*args, **kwargs):
        pytest.fail('Saved McNemar results must not be recomputed by dashboard reads')
    monkeypatch.setattr(sql_analysis, 'run', no_refit)
    widget = {'id': 'outcomes', 'kind': 'analysis', 'datasetId': dataset,
              'runId': job['id'], 'view': 'plot', 'config': {'kind': 'bar', 'title': 'Outcomes'}}
    response = client.put('/api/dashboards/paired-board', json={'name': 'Paired', 'widgets': [widget]})
    assert response.status_code == 200, response.text
    widget['config']['cross_filters'] = [{'column': 'before', 'operator': 'in', 'values': ['yes']}]
    changed = client.put('/api/dashboards/paired-board', json={
        'name': 'Filtered', 'widgets': [widget], 'revision': response.json()['revision']})
    assert changed.status_code == 200, changed.text
    restored = client.get('/api/analysis-runs/' + job['id'])
    assert restored.status_code == 200 and restored.json()['result'] == original
    board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
    public = client.get('/api/shared-dashboards/grant/widgets/outcomes/analysis')
    assert public.status_code == 200, public.text
    value = public.json()['result']
    assert value['plot'] == original['plot']
    assert dataset not in json.dumps(value) and 'provenance' not in value
    for index, table in enumerate(original['tables']):
        widget.update(view='table', tableIndex=index)
        public = client.get('/api/shared-dashboards/grant/widgets/outcomes/analysis')
        assert public.status_code == 200 and public.json()['result']['tables'] == [table]
    assert original['parameters']['positive_category'] == token


def test_public_dumbbell_complete_pairs_and_category_only_selections(paired_client):
    client = paired_client
    dataset = storage.save('paired measures', pd.DataFrame({
        'category': ['A', 'A', 'A', 'B', 'B', None, '(missing)', 'empty'],
        'before': [10., 30., None, -3., -1., 5., 7., None],
        'after': [20., None, 40., 1., 1., 5., 8., 9.],
    }))['id']
    config = {'kind': 'dumbbell', 'x': 'category', 'y': 'before',
              'secondary_y': 'after', 'aggregation': 'mean'}
    response = client.post(f'/api/datasets/{dataset}/chart', json=config)
    assert response.status_code == 200, response.text
    result = response.json()
    a = next(row for row in result['data'] if row['x'] == 'A')
    assert a['value'] == 10 and a['secondary'] == 20 and a['delta'] == 10
    assert a['count'] == 1 and a['excluded_rows'] == 2
    b = next(row for row in result['data'] if row['x'] == 'B')
    assert b['value'] == -2 and b['secondary'] == 1 and b['delta'] == 3 and b['count'] == 2
    assert result['comparison']['valid_rows'] == 5 and result['comparison']['excluded_rows'] == 3
    assert result['comparison']['excluded_categories'][0]['category'] == 'empty'
    reversed_response = client.post(f'/api/datasets/{dataset}/chart', json={
        **config, 'y': 'after', 'secondary_y': 'before'})
    assert reversed_response.status_code == 200, reversed_response.text
    reversed_a = next(row for row in reversed_response.json()['data'] if row['x'] == 'A')
    assert reversed_a['value'] == 20 and reversed_a['secondary'] == 10 and reversed_a['delta'] == -10
    widgets = [{'id': 'dumbbell', 'datasetId': dataset, 'config': config}]
    roles = shared.selectable_columns(widgets, dataset, {
        'category': 'VARCHAR', 'before': 'DOUBLE', 'after': 'DOUBLE'})
    assert roles == {'category': {'in'}}
    conditions = [choice['conditions'] for choice in result['selections']]
    assert all(all(c['column'] == 'category' and c['operator'] == 'in' for c in cs) for cs in conditions)
    assert any(c['values'] == [None] for cs in conditions for c in cs)
    assert any(c['values'] == ['(missing)'] for cs in conditions for c in cs)
    result['provenance'] = {'dataset_id': dataset}
    job = {'id': 'paired-chart', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
           'updated_at': '', 'error': None, 'result': {'value': result}}
    public = shared.scoped_job(job, 'grant')['result']['value']
    assert public['comparison'] == result['comparison'] and public['secondary_label'] == 'after'
    assert dataset not in json.dumps(public)
