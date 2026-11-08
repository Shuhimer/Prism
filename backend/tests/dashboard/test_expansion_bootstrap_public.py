"""C09 public CI artifact diagnostics preserve statuses without sibling statistics."""
import copy
import json
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import sql_analysis, storage
from app.cluster import shared_boards as shared
from app.main import app
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('constant', [False, True])
def test_public_saved_bootstrap_artifacts_scope_status_and_no_refit(tmp_path, monkeypatch, constant):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'bootstrap-public.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('private uncertainty source', pd.DataFrame({
            'visible': [7.] * 5 if constant else [-1.7e308, 1.7e308, 1.7e308, 1.7e308, 1.7e308],
            'private_sibling_measurement': [77., 78., 79., 80., 81.]}))['id']
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'bootstrap_mean_ci', 'features': ['visible', 'private_sibling_measurement'],
            'confidence_level': .99, 'hyperparameters': {'bootstrap_method': 'basic', 'bootstrap_resamples': 199}})
        job = complete(client, submitted)
        original = copy.deepcopy(job['result']['analysis'])
        receipt = original['column_results'][0]['result']['bootstrap_interval']
        assert receipt['upper_status'] == ('finite' if constant else 'overflow')
        assert receipt['upper'] == (7. if constant else None)
        widget = {'id': 'ci', 'kind': 'analysis', 'datasetId': dataset, 'runId': job['id'],
                  'columnIndex': 0, 'view': 'summary', 'config': {'kind': 'bar', 'x': 'visible'}}
        saved = client.put('/api/dashboards/ci-board', json={'name': 'Mean uncertainty', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        def no_refit(*args, **kwargs):raise AssertionError('Dashboard snapshot must not rerun bootstrap')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget['config']['cross_filters'] = [{'column': 'visible', 'operator': 'range', 'lower': 0}]
        changed = client.put('/api/dashboards/ci-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + job['id']).json()['result'] == original
        child = job['result']['analysis']['column_results'][0]['result']
        child['bootstrap_interval']['replicates'] = ['private_draws']
        child['metrics'][0]['private_raw'] = 'private_draws'
        child['bootstrap_interval']['resource_budget']['source_id'] = 'private_draws'
        child['tables'][0]['columns'].append('private_observation')
        child['tables'][0]['rows'][0]['private_observation'] = 'private_draws'
        board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source'}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        for view in ('summary', 'table', 'plot'):
            widget['view'] = view
            response = client.get('/api/shared-dashboards/grant/widgets/ci/analysis')
            assert response.status_code == 200, response.text
            public = response.json()['result']
            safe = public['bootstrap_interval']
            assert safe['confidence_level'] == .99 and safe['upper_status'] == receipt['upper_status']
            assert safe['low_tail_resolution'] and safe['coverage'] == 'pointwise'
            assert safe['cohort_sampling_seed'] == 42 and safe['resampling_seed'] == 42
            assert 'replicates' not in safe
            if view == 'summary':
                assert safe['feature'] == 'visible' and safe['estimate'] == receipt['estimate']
                assert safe['upper'] == receipt['upper'] and safe['upper_text'] == receipt['upper_text']
            else:assert {'estimate', 'lower', 'upper', 'feature'}.isdisjoint(safe)
            wire = json.dumps(public)
            assert 'private_draws' not in wire and 'private_sibling_measurement' not in wire and dataset not in wire
            assert 'private_observation' not in wire and 'multiple_testing' not in public
            assert not any('p-value' in name or 'Holm' in name for table in public['tables'] for name in table['columns'])
            if view in {'summary', 'table'}:
                assert public['tables'][0]['rows'][0]['upper_text'] == receipt['upper_text']
                if view == 'summary':
                    assert [metric['label'] for metric in public['metrics']] == ['Mean estimate', 'CI lower', 'CI upper']
                    assert public['metrics'][2]['status'] == receipt['upper_status']
            else:assert public['plot'] is None
