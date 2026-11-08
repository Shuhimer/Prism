"""C04 component-only public evidence and fixed unsupervised snapshots."""
import copy
import json
import time
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import sql_analysis, storage
from app.cluster import shared_boards as shared
from app.main import app


@pytest.mark.parametrize('mode', ['one_dimension', 'adaptive'])
def test_one_feature_component_public_snapshot_and_nested_receipt_privacy(tmp_path, monkeypatch, mode):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'mixture-public.sqlite3')
    with TestClient(app) as client:
        source = pd.DataFrame({'measure': np.random.default_rng(7).normal(size=100)})
        config = {'method': 'gaussian_mixture', 'features': ['measure'], 'execution_mode': 'exact',
                  'hyperparameters': {'mixture_components': 1, 'covariance_type': 'spherical'}}
        if mode == 'adaptive':
            source = pd.DataFrame(np.random.default_rng(7).normal(size=(300, 10)), columns=[f'x{i}' for i in range(10)])
            config = {'method': 'gaussian_mixture', 'features': list(source.columns), 'hyperparameters': {
                'mixture_components': 8, 'covariance_type': 'full', 'gmm_n_init': 3, 'max_iter': 1000}}
        dataset = storage.save('private mixture source', source)['id']
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
        assert submitted.status_code == 202, submitted.text
        identifier = submitted.json()['id']
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            job = client.get('/api/jobs/' + identifier).json()
            if job['status'] == 'succeeded':
                break
            assert job['status'] not in {'failed', 'cancelled'}, job
            time.sleep(.05)
        else:
            pytest.fail('One-component mixture did not finish')
        original = copy.deepcopy(job['result']['analysis'])
        receipt = copy.deepcopy(original['mixture_model'])
        assert receipt['features'] == config['features']
        if mode == 'one_dimension':
            assert receipt['components'] == 1 and receipt['weights'] == pytest.approx([1.])
            assert receipt['fitted_rows'] == 100
        else:
            assert receipt['components'] == 8 and 8 <= receipt['fitted_rows'] < 300
            assert original['automatic_selection']['selected_rows'] == receipt['fitted_rows']
        assert isinstance(receipt['converged'], bool)
        assert receipt['plot_coordinate_space'] == 'standardized selected complete rows'
        def no_refit(*args, **kwargs):
            pytest.fail('Saved mixture must not refit on dashboard operations')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget = {'id': 'mixture', 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier,
                  'view': 'summary', 'config': {'kind': 'histogram', 'y': config['features'][0]}}
        saved = client.put('/api/dashboards/mixture-board', json={'name': 'Mixture', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        widget['config']['cross_filters'] = [{'column': config['features'][0], 'operator': 'range', 'lower': 0}]
        changed = client.put('/api/dashboards/mixture-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + identifier).json()['result'] == original
        model = job['result']['analysis']['mixture_model']
        model['assignments'] = ['private row assignment']
        model['scaler']['private_sql'] = 'private row assignment'
        model['membership_summary']['responsibilities'] = ['private row assignment']
        model['resource_budget']['private_source_id'] = 'private row assignment'
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        response = client.get('/api/shared-dashboards/grant/widgets/mixture/analysis')
        assert response.status_code == 200, response.text
        public = response.json()['result']
        diagnostics = public['mixture_model']
        for field in ('converged', 'n_iter', 'fitted_rows', 'displayed_rows', 'components', 'covariance_type'):
            assert diagnostics[field] == receipt[field]
        assert diagnostics['feature_count'] == len(config['features'])
        assert diagnostics['projection_features'] == []
        assert isinstance(diagnostics['original_unit_range_warning'], bool)
        forbidden = {'features', 'weights', 'means_original', 'covariances_original', 'scaler',
                     'means_status', 'covariance_status', 'applied_parameters', 'membership_summary'}
        assert forbidden.isdisjoint(diagnostics)
        assert 'private row assignment' not in json.dumps(public)
        assert dataset not in json.dumps(public) and 'provenance' not in public
        assert public['automatic_selection'] == original['automatic_selection']
        widget['view'] = 'plot'
        plotted = client.get('/api/shared-dashboards/grant/widgets/mixture/analysis')
        assert plotted.status_code == 200, plotted.text
        assert plotted.json()['result']['plot']['coordinate_space'] == 'standardized selected complete rows'
        assert plotted.json()['result']['plot']['x_label'] == original['plot']['x_label']
        assert plotted.json()['result']['plot']['y_label'] == original['plot']['y_label']
        assert config['features'][0] in plotted.json()['result']['plot']['x_label']
        assert plotted.json()['result']['mixture_model']['projection_features'] == receipt['projection_features']
        plot_diagnostics = plotted.json()['result']['mixture_model']
        assert forbidden.isdisjoint(plot_diagnostics)
        for hidden in config['features'][2:]:
            assert hidden not in json.dumps(plotted.json()['result'])
        # The owner may explicitly share a table of means; only that selected
        # artifact contains them, never an accompanying portable model receipt.
        widget.update(view='table', tableIndex=2)
        tabulated = client.get('/api/shared-dashboards/grant/widgets/mixture/analysis')
        assert tabulated.status_code == 200, tabulated.text
        assert tabulated.json()['result']['tables'] == [original['tables'][2]]
        assert forbidden.isdisjoint(tabulated.json()['result']['mixture_model'])
