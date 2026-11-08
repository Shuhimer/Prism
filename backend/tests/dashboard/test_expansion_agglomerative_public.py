"""C08 hierarchy public artifacts exclude unseen feature profiles and raw trees."""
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


@pytest.mark.parametrize('baseline', [False, True])
def test_saved_hierarchy_public_minimal_metadata_and_explicit_mean_table(tmp_path, monkeypatch, baseline):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'agglo-public.sqlite3')
    frame = pd.DataFrame({'measure': [9.] * 20}) if baseline else pd.DataFrame(
        np.random.default_rng(7).normal(size=(100, 10)), columns=[f'x{i}' for i in range(10)])
    with TestClient(app) as client:
        dataset = storage.save('private hierarchy source', frame)['id']
        config = {'method': 'agglomerative_clustering', 'features': list(frame.columns),
                  'hyperparameters': {'agglomerative_clusters': 1 if baseline else 3}}
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
        assert submitted.status_code == 202, submitted.text
        identifier = submitted.json()['id']
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            job = client.get('/api/jobs/' + identifier).json()
            if job['status'] == 'succeeded':break
            assert job['status'] not in {'failed', 'cancelled'}, job
            time.sleep(.05)
        else:pytest.fail('Hierarchy snapshot did not finish')
        original = copy.deepcopy(job['result']['analysis'])
        assert original['agglomerative_model']['clusters'] == (1 if baseline else 3)
        def no_refit(*args, **kwargs):pytest.fail('Saved hierarchy cannot refit on dashboard edits')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget = {'id': 'hierarchy', 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier,
                  'view': 'plot', 'config': {'kind': 'scatter', 'x': frame.columns[0], 'y': frame.columns[0]}}
        saved = client.put('/api/dashboards/hierarchy-board', json={'name': 'Hierarchy', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        widget['config']['cross_filters'] = [{'column': frame.columns[0], 'operator': 'range', 'lower': 0}]
        changed = client.put('/api/dashboards/hierarchy-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + identifier).json()['result'] == original
        model = job['result']['analysis']['agglomerative_model']
        model['children'] = ['private tree']
        model['centroids'] = ['private tree']
        model['scaler'] = {'center': ['private tree']}
        model['resource_budget']['source_id'] = 'private tree'
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        response = client.get('/api/shared-dashboards/grant/widgets/hierarchy/analysis')
        assert response.status_code == 200, response.text
        public = response.json()['result']
        assert public['agglomerative_model']['projection_features'] == list(frame.columns[:2])
        assert {'features', 'centroids', 'scaler', 'children', 'assignments', 'leaf_ids'}.isdisjoint(public['agglomerative_model'])
        for hidden in list(frame.columns[2:]):assert hidden not in json.dumps(public)
        assert 'private tree' not in json.dumps(public) and dataset not in json.dumps(public)
        widget.update(view='table', tableIndex=1)
        table = client.get('/api/shared-dashboards/grant/widgets/hierarchy/analysis')
        assert table.status_code == 200 and table.json()['result']['tables'] == [original['tables'][1]]
        assert table.json()['result']['agglomerative_model']['projection_features'] == []
