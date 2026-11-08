"""C10 stored density plots disclose noise diagnostics, not hidden fit profiles."""
import copy
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import sql_analysis, storage
from app.cluster import shared_boards as shared
from app.main import app
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('case', ['all_noise', 'single', 'many_features'])
def test_public_density_saved_plot_scope_noise_and_no_refit(tmp_path, monkeypatch, case):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'density-public.sqlite3')
    frame = pd.DataFrame({'visible': [0., 1., 2.]}) if case == 'all_noise' else (
        pd.DataFrame({'visible': [7.] * 12}) if case == 'single' else pd.DataFrame(
            np.random.default_rng(11).normal(size=(100, 10)), columns=[f'feature{i}' for i in range(10)]))
    with TestClient(app) as client:
        dataset = storage.save('private density source', frame)['id']
        config = {'method': 'hdbscan', 'features': list(frame.columns), 'hyperparameters': {
            'hdbscan_min_cluster_size': 5, 'hdbscan_min_samples': 2, 'hdbscan_allow_single_cluster': case == 'single'}}
        job = complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config))
        original = copy.deepcopy(job['result']['analysis'])
        model = original['density_model']
        if case == 'all_noise':assert model['cluster_count'] == 0 and model['noise_count'] == model['fitted_rows'] == 3
        if case == 'single':assert model['cluster_count'] == 1 and model['noise_count'] == 0
        assert model['fitted_rows'] == len(frame) and model['excluded_invalid_rows'] == 0
        widget = {'id': 'density', 'kind': 'analysis', 'datasetId': dataset, 'runId': job['id'],
                  'view': 'plot', 'config': {'kind': 'scatter', 'x': frame.columns[0], 'y': frame.columns[0]}}
        saved = client.put('/api/dashboards/density-board', json={'name': 'Density exploration', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        def no_refit(*args, **kwargs):pytest.fail('Saved density widgets must not refit')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget['config']['cross_filters'] = [{'column': frame.columns[0], 'operator': 'range', 'lower': 0}]
        changed = client.put('/api/dashboards/density-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + job['id']).json()['result'] == original
        value = job['result']['analysis']['density_model']
        value.update(assignments=['private memberships'], tree=['private memberships'],
                     mean_profiles=['private memberships'], scaler={'center': ['private memberships']})
        value['resource_budget']['sql'] = 'private memberships'
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        response = client.get('/api/shared-dashboards/grant/widgets/density/analysis')
        assert response.status_code == 200, response.text
        public = response.json()['result']
        assert public['density_model']['projection_features'] == list(frame.columns[:2])
        assert public['density_model']['noise_count'] == model['noise_count']
        assert {'features', 'assignments', 'tree', 'mean_profiles', 'scaler'}.isdisjoint(public['density_model'])
        for hidden in list(frame.columns[2:]):assert hidden not in json.dumps(public)
        assert 'private memberships' not in json.dumps(public) and dataset not in json.dumps(public)
        widget.update(view='table', tableIndex=1)
        table = client.get('/api/shared-dashboards/grant/widgets/density/analysis')
        assert table.status_code == 200 and table.json()['result']['tables'] == [original['tables'][1]]
        assert table.json()['result']['density_model']['projection_features'] == []
