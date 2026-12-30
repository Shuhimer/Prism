"""C03 saved/public Fisher evidence keeps unavailable components explicit."""
import copy
import json
import time
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, sql_analysis, storage
from app.cluster import shared_boards as shared
from app.main import app


@pytest.fixture
def fisher_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'fisher-public.sqlite3')
    with TestClient(app) as client:
        yield client


def finish(client, response):
    assert response.status_code == 202, response.text
    identifier = response.json()['id']
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        if job['status'] == 'succeeded':
            return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('Fisher snapshot job did not finish')


@pytest.mark.parametrize('counts,expected', [
    ((2500, 2500, 2500, 2500), 'unavailable_budget'),
    ((5, 0, 0, 5), 'infinite'),
    ((3200, 800, 800, 3200), 'underflow'),
    ((10000, 0, 0, 1), 'unavailable_selected_levels'),
    ((6, 2, 1, 4), 'unavailable_timeout'),
])
def test_saved_public_fisher_preserves_status_and_confidence(fisher_client, monkeypatch, counts, expected):
    client = fisher_client
    a, b, c, d = counts
    dataset = storage.save('private Fisher source', pd.DataFrame({
        'row': ['A'] * (a + b) + ['B'] * (c + d),
        'column': ['x'] * a + ['y'] * b + ['x'] * c + ['y'] * d,
    }))['id']
    config = {'method': 'fisher_exact', 'features': ['row', 'column'], 'confidence_level': .9}
    if expected == 'unavailable_timeout':
        # Exercise the actual static worker under an accelerated startup deadline;
        # startup cannot emit p before this timeout. No solver result is mocked.
        from app.features.analytics import fisher
        monkeypatch.setattr(fisher, 'WORKER_STARTUP_TIMEOUT_SECONDS', .001)
    if expected == 'unavailable_selected_levels':
        config.update(execution_mode='sample', sample_size=5)
    job = finish(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config))
    original = copy.deepcopy(job['result']['analysis'])
    receipt = original['inference']
    assert receipt['confidence_level'] == .9
    if expected == 'infinite':
        assert receipt['odds_ratio_status'] == 'infinite'
        assert receipt['ci_upper_status'] == 'unbounded' and receipt['ci_upper'] is None
    elif expected == 'underflow':
        assert receipt['p_status'] == 'underflow' and receipt['p_value'] == 0
    elif expected == 'unavailable_selected_levels':
        assert receipt['p_status'] == expected and receipt['p_value'] is None
        assert receipt['effect_status'] == expected and receipt['conditional_odds_ratio'] is None
        assert original['used_rows'] == 5
        assert original['automatic_selection']['eligible_rows'] == 10001
    elif expected == 'unavailable_timeout':
        assert receipt['p_status'] == expected and receipt['p_value'] is None
        assert receipt['effect_status'] == expected and receipt['conditional_odds_ratio'] is None
        assert original['used_rows'] == 13
    else:
        assert receipt['effect_status'] == expected
        assert receipt['conditional_odds_ratio'] is None and receipt['ci_lower'] is None
    def no_refit(*args, **kwargs):
        pytest.fail('Dashboard must not rerun stored Fisher inference')
    monkeypatch.setattr(sql_analysis, 'run', no_refit)
    widget = {'id': 'fisher', 'kind': 'analysis', 'datasetId': dataset, 'runId': job['id'],
              'view': 'summary', 'config': {'kind': 'mosaic', 'x': 'row', 'group': 'column'}}
    saved = client.put('/api/dashboards/fisher-board', json={'name': 'Fisher', 'widgets': [widget]})
    assert saved.status_code == 200, saved.text
    widget['config']['cross_filters'] = [{'column': 'row', 'operator': 'in', 'values': ['A']}]
    changed = client.put('/api/dashboards/fisher-board', json={
        'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
    assert changed.status_code == 200, changed.text
    assert client.get('/api/analysis-runs/' + job['id']).json()['result'] == original
    # Unknown receipt fields cannot become a side channel in shared/AI output.
    job['result']['analysis']['inference']['private_sql'] = 'private-source-secret'
    job['result']['analysis']['inference']['row_levels'][0]['private_token'] = 'private-source-secret'
    board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
    public = client.get('/api/shared-dashboards/grant/widgets/fisher/analysis')
    assert public.status_code == 200, public.text
    value = public.json()['result']
    assert value['inference'] == receipt
    assert value['automatic_selection'] == original['automatic_selection']
    assert dataset not in json.dumps(value) and 'private-source-secret' not in json.dumps(value)
    assert 'provenance' not in value
    for view in ('plot', 'table'):
        widget.update(view=view, tableIndex=0)
        public_view = client.get('/api/shared-dashboards/grant/widgets/fisher/analysis')
        assert public_view.status_code == 200, public_view.text
        assert public_view.json()['result']['inference'] == receipt
    monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: job)
    summary = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
    assert summary['inference'] == receipt
    assert 'private-source-secret' not in json.dumps(summary['inference'])
