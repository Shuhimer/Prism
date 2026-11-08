"""C05 public/saved KS tiny samples and distinct numeric-zero semantics."""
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


@pytest.mark.parametrize('case', ['tiny_fallback', 'exact_underflow', 'asymp_zero', 'cohort'])
def test_actual_ks_public_saved_status_and_safe_single_summary(tmp_path, monkeypatch, case):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ks-public.sqlite3')
    if case == 'exact_underflow':
        values, labels, method = list(range(10000)), ['A'] * 5000 + ['B'] * 5000, 'exact'
    elif case == 'cohort':
        values, labels, method = list(range(200)), ['A'] * 100 + ['B'] * 100, 'exact'
    elif case == 'asymp_zero':
        values, labels, method = [0., 1., 2., 3.], ['A', 'B', 'B', 'B'], 'asymp'
    else:
        values, labels, method = [0., 1.], ['A', 'B'], 'asymp'
    with TestClient(app) as client:
        dataset = storage.save('private KS source', pd.DataFrame({'measure': values, 'group': labels}))['id']
        config = {'method': 'ks_2samp', 'features': ['measure'], 'group': 'group',
                  'hyperparameters': {'ks_p_method': method, 'ks_alternative': 'two-sided'}}
        if case == 'cohort':
            config.update(execution_mode='sample', sample_size=20)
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
            pytest.fail('KS job did not finish')
        original = copy.deepcopy(job['result']['analysis'])
        receipt = copy.deepcopy(original['ks_test'])
        assert receipt['requested_p_method'] == method
        if case == 'tiny_fallback':
            assert receipt['p_value'] == 1 and receipt['actual_p_method'] == 'exact' and receipt['fallback_reason']
        elif case == 'cohort':
            assert receipt['selected_rows'] == 20
            assert sum(group['selected_rows'] for group in receipt['group_counts']) == 20
            assert sum(group['eligible_rows'] for group in receipt['group_counts']) == 200
        else:
            assert receipt['p_value'] == 0
            assert receipt['p_status'] == ('underflow' if case == 'exact_underflow' else 'zero_approximation')
        def no_refit(*args, **kwargs):
            pytest.fail('Stored KS results must not refit on dashboard changes')
        monkeypatch.setattr(sql_analysis, 'run', no_refit)
        widget = {'id': 'ks', 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier,
                  'view': 'summary', 'config': {'kind': 'histogram', 'y': 'measure'}}
        saved = client.put('/api/dashboards/ks-board', json={'name': 'KS', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        widget['config']['cross_filters'] = [{'column': 'group', 'operator': 'in', 'values': ['A']}]
        changed = client.put('/api/dashboards/ks-board', json={
            'name': 'Filtered', 'widgets': [widget], 'revision': saved.json()['revision']})
        assert changed.status_code == 200, changed.text
        assert client.get('/api/analysis-runs/' + identifier).json()['result'] == original
        child = job['result']['analysis']['ks_test']
        child['raw_values'] = ['private sample']
        child['group_counts'][0]['private_source_id'] = 'private sample'
        child['ecdf_display']['points'] = ['private sample']
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        for view in ('summary', 'plot', 'table'):
            widget.update(view=view, tableIndex=0)
            response = client.get('/api/shared-dashboards/grant/widgets/ks/analysis')
            assert response.status_code == 200, response.text
            public = response.json()['result']
            assert public['ks_test'] == receipt
            assert 'private sample' not in json.dumps(public)
            assert dataset not in json.dumps(public) and 'provenance' not in public
            if view == 'plot':
                assert public['plot'] == original['plot']
        monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: job)
        summary = agent.analysis_result(agent.AnalysisResultTool(job_id=identifier))
        assert summary['ks_test'] == receipt and summary['tables'] == [] and 'plot' not in summary


def test_public_ks_batch_combined_and_child_receipts_are_bounded_and_private(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ks-batch-public.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('private independent batch', pd.DataFrame({
            'first': [0., 1., 2., 3.], 'second': [7.] * 4, 'group': ['A', 'A', 'B', 'B']}))['id']
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'ks_2samp', 'features': ['first', 'second'], 'group': 'group'})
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
            pytest.fail('KS batch did not finish')
        source = job['result']['analysis']
        expected = [copy.deepcopy(entry['result']['ks_test']) for entry in source['column_results']]
        widget = {'id': 'ks-batch', 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier,
                  'view': 'table', 'tableIndex': 0, 'config': {'kind': 'histogram', 'y': 'first'}}
        saved = client.put('/api/dashboards/ks-batch-board', json={'name': 'KS batch', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        source['column_results'][0]['result']['ks_test']['private_sql'] = 'private batch rows'
        source['column_results'][0]['result']['ks_test']['group_counts'][0]['source_id'] = 'private batch rows'
        source['tables'][0]['columns'].append('raw_sample')
        source['tables'][0]['rows'][0]['raw_sample'] = 'private batch rows'
        board = {'grant_id': 'grant', 'owner_subject': 'owner', 'workspace': 'source', 'widgets': [widget]}
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: job)
        for view in ('summary', 'table'):
            widget['view'] = view
            response = client.get('/api/shared-dashboards/grant/widgets/ks-batch/analysis')
            assert response.status_code == 200, response.text
            result = response.json()['result']
            assert len(result['column_results']) == 2 and len(result['tables'][0]['rows']) == 2
            assert result['column_results'][0]['ks_test'] == expected[0]
            assert result['column_results'][1]['ks_test'] == expected[1]
            assert {'p_status', 'actual_p_method', 'requested_p_method', 'group_counts'} <= set(result['tables'][0]['columns'])
            assert 'private batch rows' not in json.dumps(result) and dataset not in json.dumps(result)
        widget.update(view='plot', columnIndex=0)
        response = client.get('/api/shared-dashboards/grant/widgets/ks-batch/analysis')
        assert response.status_code == 200, response.text
        assert response.json()['result']['ks_test'] == expected[0]
