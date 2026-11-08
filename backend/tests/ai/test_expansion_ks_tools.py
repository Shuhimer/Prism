"""C05 real independent-feature submissions retain Holm/status evidence safely."""
import copy
import json
import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool


def completed(client, identifier):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        response = client.get('/api/jobs/' + identifier)
        assert response.status_code == 200, response.text
        job = response.json()
        if job['status'] == 'succeeded':
            return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('KS job did not complete')


def test_actual_ks_batch_provider_submission_and_safe_combined_summary(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ks-tools.sqlite3')
    rng = np.random.default_rng(42)
    first = rng.normal(size=100)
    first[:10] = np.nan
    frame = pd.DataFrame({
        'group': ['A'] * 100 + ['B'] * 100 + [None],
        'shift': [*first, *rng.normal(loc=2, size=100), 5.],
        'constant': [7.] * 201,
        'failed': [1.] * 100 + [None] * 101,
        'unused': [None] * 201,
    })
    with TestClient(app) as client:
        dataset = storage.save('independent columns', frame)['id']
        config = {'method': 'ks_2samp', 'features': ['shift', 'constant', 'failed'], 'group': 'group',
                  'target': 'unused', 'order_column': 'unused', 'event_column': 'unused',
                  'hyperparameters': {'ks_p_method': 'exact', 'ks_alternative': 'two-sided'}}
        captured = {}
        def provider(messages, tools, deadline):
            results = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
            if not results:
                return {'tool_calls': [tool('analysis_catalog', {}, 'catalog'),
                                      tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
            captured['submitted'] = results
            return {'content': 'Submitted three independent feature tests.'}
        monkeypatch.setattr(agent, 'provider', provider)
        reply = agent.chat(request(dataset))
        assert not any(t['summary'].startswith('Rejected') for t in reply['tools'])
        assert any('ks_2samp' in c['methods'] for c in captured['submitted']['catalog']['categories'])
        job = completed(client, captured['submitted']['run']['id'])
        source = job['result']['analysis']
        entries = source['column_results']
        assert [entry['status'] for entry in entries] == ['succeeded', 'succeeded', 'failed']
        assert entries[0]['result']['used_rows'] == 190 and entries[1]['result']['used_rows'] == 200
        assert entries[0]['result']['multiple_testing']['family_size'] == 3
        shift_metrics = {metric['label']: metric['value'] for metric in entries[0]['result']['metrics']}
        assert shift_metrics['p-value (Holm)'] == pytest.approx(3 * shift_metrics['p-value'])
        assert entries[1]['result']['ks_test']['statistic'] == 0
        assert entries[1]['result']['ks_test']['p_value'] == 1
        assert entries[1]['result']['ks_test']['statistic_sign'] == 0
        expected = [copy.deepcopy(entry['result']['ks_test']) for entry in entries[:2]]
        for entry in entries[:2]:
            receipt = entry['result']['ks_test']
            receipt['raw_values'] = ['private sample']
            receipt['group_counts'][0]['private_source_id'] = 'private sample'
            receipt['ecdf_display']['points'] = ['private sample']
        source['tables'][0]['columns'].append('raw_sample')
        source['tables'][0]['rows'][0]['raw_sample'] = 'private sample'
        monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: job)
        def read_provider(messages, tools, deadline):
            results = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
            if not results:
                return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'read')]}
            captured['summary'] = results['read']
            return {'content': 'Read raw and Holm-adjusted results with computation status.'}
        monkeypatch.setattr(agent, 'provider', read_provider)
        agent.chat(request(dataset))
        summary = captured['summary']
        assert len(summary['column_results']) == 3 and len(summary['tables']) == 1
        for index in range(2):
            assert summary['column_results'][index]['ks_test'] == expected[index]
            assert summary['column_results'][index]['multiple_testing']['family_size'] == 3
        combined = summary['tables'][0]
        assert {'p_status', 'requested_p_method', 'actual_p_method', 'group_counts', 'p-value (Holm)'} <= set(combined['columns'])
        assert len(combined['rows']) == 3 and combined['rows'][2]['status'] == 'failed'
        assert 'private sample' not in json.dumps(summary) and 'plot' not in summary


def test_actual_single_ks_provider_tiny_sample_and_followup(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ks-single-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('one subject per independent group', pd.DataFrame({
            'measure': [0., 1.], 'group': ['A', 'B']}))['id']
        captured = {}
        def submit_provider(messages, tools, deadline):
            results = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not results:
                return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': {
                    'method': 'ks_2samp', 'features': ['measure'], 'group': 'group',
                    'hyperparameters': {'ks_p_method': 'asymp'}}}, 'run')]}
            captured['job'] = results[-1]['id']
            return {'content': 'Submitted the tiny independent groups.'}
        monkeypatch.setattr(agent, 'provider', submit_provider)
        agent.chat(request(dataset))
        completed(client, captured['job'])
        def read_provider(messages, tools, deadline):
            results = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not results:
                return {'tool_calls': [tool('get_analysis_result', {'job_id': captured['job']}, 'read')]}
            captured['summary'] = results[-1]
            return {'content': 'Read the explicitly announced exact fallback.'}
        monkeypatch.setattr(agent, 'provider', read_provider)
        agent.chat(request(dataset))
        receipt = captured['summary']['ks_test']
        assert receipt['requested_p_method'] == 'asymp' and receipt['actual_p_method'] == 'exact'
        assert receipt['p_value'] == 1 and receipt['fallback_reason']
        assert captured['summary']['tables'] == [] and 'plot' not in captured['summary']


def test_actual_thirty_feature_ks_family_fits_safe_summary_bound(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ks-thirty.sqlite3')
    with TestClient(app) as client:
        frame = pd.DataFrame({f'feature{i}': [0., 1., 2., 3.] for i in range(30)})
        frame['group'] = ['A', 'A', 'B', 'B']
        dataset = storage.save('thirty independent measurements', frame)['id']
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'ks_2samp', 'features': [f'feature{i}' for i in range(30)], 'group': 'group'})
        assert submitted.status_code == 202, submitted.text
        completed(client, submitted.json()['id'])
        summary = agent.analysis_result(agent.AnalysisResultTool(job_id=submitted.json()['id']))
        assert len(summary['column_results']) == 30 and len(summary['tables'][0]['rows']) == 30
        assert all(item['multiple_testing']['family_size'] == 30 for item in summary['column_results'])
        assert len(json.dumps(summary, ensure_ascii=False)) < 64000
