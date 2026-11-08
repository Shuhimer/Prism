"""C06 minimal shared diagnostics and explicitly selected group-stat artifacts."""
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


@pytest.mark.parametrize('case', ['computed', 'zero', 'missing', 'range'])
def test_welch_saved_public_minimal_receipt_and_selected_table(tmp_path, monkeypatch, case):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'welch-public.sqlite3')
    if case == 'computed':
        values = [1., 2., 3., 4., 1., 4., 7., 10., 13., 3., 4., 4., 5., 5., 6.]
        labels = ['A'] * 4 + ['B'] * 5 + ['C'] * 6
    elif case == 'range':
        values, labels = [-1e308, 1e308, -1e-300, 1e-300], ['A', 'A', 'B', 'B']
    else:
        values = [1., 2., 3., *([2., 2., 2.] if case == 'zero' else [None] * 3), 3., 4., 5.]
        labels = ['A'] * 3 + ['B'] * 3 + ['C'] * 3
    with TestClient(app) as client:
        dataset = storage.save('private grouped source', pd.DataFrame({'measure': values, 'group': labels}))['id']
        config = {'method': 'welch_anova', 'features': ['measure'], 'group': 'group'}
        validated = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config)
        assert validated.status_code == 200 and validated.json()['valid'], validated.text
        response = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
        assert response.status_code == 202, response.text
        identifier = response.json()['id']
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            job = client.get('/api/jobs/' + identifier).json()
            if job['status'] == 'succeeded':break
            assert job['status'] not in {'failed', 'cancelled'}, job
            time.sleep(.05)
        else:pytest.fail('Welch job did not finish')
        original = copy.deepcopy(job['result']['analysis'])
        receipt = original['welch_test']
        if case == 'computed':
            assert receipt['statistic'] == pytest.approx(3.961113648764343)
            assert receipt['df2'] == pytest.approx(6.316418003873311)
            assert receipt['p_value'] == pytest.approx(.0767642732851859)
        elif case == 'range':
            assert receipt['test_status'] == 'computed' and receipt['p_value'] == 1
            assert receipt['groups'][0]['variance_status'] == 'overflow'
        else:
            assert receipt['p_value'] is None
            assert receipt['test_status'] == ('unavailable_zero_variance' if case == 'zero' else 'unavailable_group_size')
        def no_refit(*args, **kwargs):pytest.fail('Saved Welch inference must not rerun')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget = {'id': 'welch', 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier,
                  'view': 'summary', 'config': {'kind': 'histogram', 'y': 'measure'}}
        saved = client.put('/api/dashboards/welch-board', json={'name': 'Welch', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        widget['config']['cross_filters'] = [{'column': 'group', 'operator': 'in', 'values': ['A']}]
        changed = client.put('/api/dashboards/welch-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + identifier).json()['result'] == original
        injected = job['result']['analysis']['welch_test']
        injected['raw_rows'] = ['private observations']
        injected['groups'][0]['private_sql'] = 'private observations'
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        public = client.get('/api/shared-dashboards/grant/widgets/welch/analysis')
        assert public.status_code == 200, public.text
        evidence = public.json()['result']['welch_test']
        assert evidence['test_status'] == receipt['test_status'] and evidence['p_value'] == receipt['p_value']
        assert len(evidence['groups']) == len(receipt['groups'])
        assert all(not {'mean', 'mean_text', 'variance', 'variance_text', 'relative_weight'} & group.keys() for group in evidence['groups'])
        assert 'private observations' not in json.dumps(public.json()) and dataset not in json.dumps(public.json())
        widget.update(view='table', tableIndex=1)
        table = client.get('/api/shared-dashboards/grant/widgets/welch/analysis')
        assert table.status_code == 200 and table.json()['result']['tables'] == [original['tables'][1]]
        monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: job)
        authorized = agent.analysis_result(agent.AnalysisResultTool(job_id=identifier))
        assert all('mean' in group and 'variance' in group for group in authorized['welch_test']['groups'])
        assert 'private observations' not in json.dumps(authorized)
