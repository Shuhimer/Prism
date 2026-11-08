"""C07 saved component artifacts retain edge nulls and minimal public context."""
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


@pytest.mark.parametrize('model', ['additive', 'multiplicative'])
def test_saved_seasonal_minimal_receipt_and_explicit_component_artifacts(tmp_path, monkeypatch, model):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'seasonal-public.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('positive regular series', pd.DataFrame({
            'order': range(8), 'measure': [7., 9., 11., 13.] * 2}))['id']
        config = {'method': 'seasonal_decompose', 'features': ['measure'], 'order_column': 'order',
                  'hyperparameters': {'seasonal_period': 4, 'seasonal_model': model, 'seasonal_component_view': 'seasonal'}}
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
        assert submitted.status_code == 202, submitted.text
        identifier = submitted.json()['id']
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            job = client.get('/api/jobs/' + identifier).json()
            if job['status'] == 'succeeded':break
            assert job['status'] not in {'failed', 'cancelled'}, job
            time.sleep(.05)
        else:pytest.fail('Seasonal snapshot job did not finish')
        original = copy.deepcopy(job['result']['analysis'])
        evidence = original['decomposition']
        assert evidence['model'] == model and evidence['period'] == 4 and evidence['edge_null_rows'] == 4
        if model == 'multiplicative':
            assert evidence['component_units']['seasonal'] == 'dimensionless'
        def no_refit(*args, **kwargs):pytest.fail('Saved decomposition must not refit')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget = {'id': 'seasonal', 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier,
                  'view': 'summary', 'config': {'kind': 'line', 'x': 'order', 'y': 'measure'}}
        saved = client.put('/api/dashboards/seasonal-board', json={'name': 'Seasonal', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        widget['config']['cross_filters'] = [{'column': 'order', 'operator': 'range', 'lower': 4}]
        changed = client.put('/api/dashboards/seasonal-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + identifier).json()['result'] == original
        receipt = job['result']['analysis']['decomposition']
        receipt['phase_values'] = ['private component pattern']
        receipt['observed_rows'] = ['private component pattern']
        receipt['scope']['private_source_id'] = 'private component pattern'
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        summary = client.get('/api/shared-dashboards/grant/widgets/seasonal/analysis')
        assert summary.status_code == 200, summary.text
        public = summary.json()['result']
        assert public['decomposition']['component_units'] == evidence['component_units']
        assert public['decomposition']['edge_null_rows'] == 4
        assert 'private component pattern' not in json.dumps(public) and dataset not in json.dumps(public)
        assert all(table['title'] != 'Decomposition components' for table in public['tables'])
        widget['view'] = 'plot'
        plotted = client.get('/api/shared-dashboards/grant/widgets/seasonal/analysis')
        assert plotted.status_code == 200 and plotted.json()['result']['plot'] == original['plot']
        widget.update(view='table', tableIndex=0)
        components = client.get('/api/shared-dashboards/grant/widgets/seasonal/analysis')
        assert components.status_code == 200 and components.json()['result']['tables'] == [original['tables'][0]]
