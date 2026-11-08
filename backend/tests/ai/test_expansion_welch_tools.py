"""C06 authorized overview/detail reporting and bounded 30-by-20 families."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool
from ..support.analysis_jobs import complete


def test_actual_thirty_by_twenty_welch_provider_overview_and_detail(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'welch-tools.sqlite3')
    rng = np.random.default_rng(42)
    frame = pd.DataFrame(rng.normal(size=(80, 30)), columns=[f'feature{i}' for i in range(30)])
    frame['group'] = [f'G{i:02}' for i in range(20) for _ in range(4)]
    with TestClient(app) as client:
        dataset = storage.save('thirty independent group comparisons', frame)['id']
        captured = {}
        def submit_provider(messages, tools, deadline):
            receipts = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not receipts:
                return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': {
                    'method': 'welch_anova', 'features': [f'feature{i}' for i in range(30)], 'group': 'group'}}, 'run')]}
            captured['job_id'] = receipts[-1]['id']
            return {'content': 'Submitted full-group Welch comparisons.'}
        monkeypatch.setattr(agent, 'provider', submit_provider)
        agent.chat(request(dataset))
        job = complete(client, captured['job_id'])
        def read_provider(messages, tools, deadline):
            receipts = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
            if 'overview' not in receipts:
                return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'overview')]}
            if 'detail' not in receipts:
                captured['overview'] = receipts['overview']
                return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id'], 'column_index': 7}, 'detail')]}
            captured['detail'] = receipts['detail']
            return {'content': 'Read every test and the selected group detail.'}
        monkeypatch.setattr(agent, 'provider', read_provider)
        agent.chat(request(dataset))
        overview, detail = captured['overview'], captured['detail']
        assert len(overview['tables'][0]['rows']) == len(overview['column_results']) == 30
        assert len(json.dumps(overview, ensure_ascii=False)) < 64000
        assert overview['group_details']['omitted'] is True
        assert overview['multiple_testing']['family_size'] == 30
        assert {'Welch F', 'df1', 'df2', 'p-value', 'p-value (Holm)', 'test_status', 'p_status', 'group_counts'} <= set(overview['tables'][0]['columns'])
        assert all(child['welch_test']['group_details_omitted'] for child in overview['column_results'])
        assert detail['column_index'] == 7 and detail['column'] == 'feature7'
        assert detail['multiple_testing']['family_size'] == detail['requested_family_size'] == 30
        assert len(detail['welch_test']['groups']) == len(detail['tables'][1]['rows']) == 20
        assert all('mean' in group and 'variance' in group for group in detail['welch_test']['groups'])
        assert 'plot' not in detail


def test_indexed_result_authorizes_before_bounds_and_preserves_failed_column(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'indexed-results.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('partial independent test', pd.DataFrame({
            'good': [0., 1., 2., 3., 4., 5.], 'failed': [0., 1., 2., None, None, None],
            'group': ['A'] * 3 + ['B'] * 3}))['id']
        job = complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'ks_2samp', 'features': ['good', 'failed'], 'group': 'group'}))
        failure = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'], column_index=1))
        assert failure['column_status'] == 'failed' and failure['error']
        assert failure['multiple_testing']['family_size'] == failure['requested_family_size'] == 2
        assert failure['tables'] == [] and failure['metrics'] == []
        with pytest.raises(HTTPException) as invalid:
            agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'], column_index=1000))
        assert invalid.value.status_code == 422
        single = complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'ks_2samp', 'features': ['good'], 'group': 'group'}))
        with pytest.raises(HTTPException) as nonbatch:
            agent.analysis_result(agent.AnalysisResultTool(job_id=single['id'], column_index=0))
        assert nonbatch.value.status_code == 422
        seen = []
        def unauthorized(identifier):
            seen.append(identifier)
            raise HTTPException(403, 'Unauthorized job')
        monkeypatch.setattr(agent.jobs, 'get', unauthorized)
        with pytest.raises(HTTPException) as denied:
            agent.analysis_result(agent.AnalysisResultTool(job_id='other-actor-job', column_index=1000))
        assert denied.value.status_code == 403 and seen == ['other-actor-job']


def test_all_unavailable_welch_family_remains_descriptive(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'welch-unavailable.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('constant group evidence', pd.DataFrame({
            'first': [1., 1., 2., 2.], 'second': [None, None, 3., 3.], 'group': ['A', 'A', 'B', 'B']}))['id']
        job = complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'welch_anova', 'features': ['first', 'second'], 'group': 'group'}))
        summary = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
        assert summary['multiple_testing']['family_size'] == 2
        assert summary['multiple_testing']['status'] == 'no_available_p_values'
        assert all(child['welch_test']['p_value'] is None for child in summary['column_results'])
        detail = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'], column_index=1))
        assert len(detail['welch_test']['groups']) == 2 and detail['welch_test']['groups'][0]['n'] == 0
        assert detail['welch_test']['test_status'] == 'unavailable_group_size'
