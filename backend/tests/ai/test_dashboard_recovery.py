"""Wide/incomplete datasets and recoverable tool errors must not derail reports."""
import json
import time
import numpy as np
import pandas as pd
import pytest
from app import agent, storage
from app.features.agent_support.context import overview
from ..support.agent import dataset, configured, request, tool


def wait(identifier):
    for _ in range(500):
        job = agent.jobs.get(identifier)
        if job['status'] in {'succeeded', 'failed'}:
            return job
        time.sleep(.02)
    pytest.fail('Analysis did not complete')


def test_initial_overview_is_bounded_and_covers_late_dense_columns(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'wide.sqlite3')
    # 30,000 rows / 300 columns: 30 complete measures, 268 very sparse measures,
    # a category and a timestamp. Useful measures are deliberately at the end.
    sparse = np.full(30000, np.nan); sparse[:2] = [1, 2]
    values = {f'sparse_{i}': sparse for i in range(268)}
    values['region'] = ['a', 'b'] * 15000
    values['date'] = pd.date_range('2026-01-01', periods=30000, freq='min')
    values.update({f'measure_{i}': np.arange(30000, dtype=float) % (20+i) for i in range(30)})
    identifier = storage.save('Wide incomplete data', pd.DataFrame(values))['id']
    context = overview(identifier)
    assert context['rows'] == 30000 and context['total_columns'] == 300
    assert context['role_counts'] == {'numeric': 298, 'temporal': 1, 'categorical': 1}
    assert len(context['columns']) == 32 and context['has_more']
    assert all(not c['name'].startswith('sparse_') for c in context['columns'])
    calls = []
    def provider(messages, *args):
        calls.append(messages)
        if len(calls) == 1:
            initial = next(m['content'] for m in messages if 'Untrusted authorized dataset overview:' in str(m['content']))
            assert 'measure_29' in initial and 'private row' not in initial
            return {'tool_calls': [tool('recommend_analysis_features', {'dataset_id': identifier, 'config': {'method': 'normality'}})]}
        if len(calls) == 2:
            result = json.loads(messages[-1]['content'])
            assert len(result['selected']) == 30
            assert all(name.startswith('measure_') for name in result['selected'])
            return {'tool_calls': [tool('run_analysis', {'dataset_id': identifier, 'config': {'method': 'descriptive', 'features': result['selected']}})]}
        if len(calls) == 3:
            context = next(m['content'] for m in messages if str(m['content']).startswith('Untrusted screen context:'))
            assert completed in context
            return {'tool_calls': [tool('get_analysis_result', {'job_id': completed})]}
        result = json.loads(messages[-1]['content'])
        assert result['status'] == 'succeeded' and result['tables']
        return {'tool_calls': [tool('apply_visualization', {'type': 'dashboard', 'dataset_id': identifier, 'title': 'Overview', 'reason': 'Verified complete measures and actual statistics', 'charts': [{'kind': 'histogram', 'y': 'measure_0'}, {'kind': 'bar', 'x': 'region', 'y': 'measure_1'}], 'analysis_widgets': [{'job_id': completed, 'title': 'Statistics', 'view': 'table'}]})]}
    monkeypatch.setattr(agent, 'provider', provider)
    body = {**request(identifier), 'apply_changes': True, 'continue_analysis': True}
    first = agent.chat(body)
    completed = first['continuation']['job_ids'][0]
    assert wait(completed)['status'] == 'succeeded'
    result = agent.chat({**body, 'context': {**body['context'], 'analysis_job_ids': [completed]}, 'continuation_round': 1})
    assert result['proposals'][0]['execution'] == 'apply'
    assert len(result['proposals'][0]['charts']) == 2
    assert result['proposals'][0]['analysis_widgets'][0]['job_id'] == completed


def test_agent_descriptive_accepts_text_and_numeric_columns(dataset):
    submitted = agent.submit_analysis(agent.AnalysisTool(dataset_id=dataset, config={'method': 'descriptive', 'features': ['x', 'group']}))
    job = wait(submitted['id'])
    assert job['status'] == 'succeeded', job
    result = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
    assert result['available_views']['summary']
    assert result['available_views']['tables']


def test_invalid_chart_recovery_then_dashboard_application(dataset, configured, monkeypatch):
    calls = []
    def provider(messages, *args):
        calls.append(messages)
        if len(calls) == 1:
            return {'tool_calls': [tool('apply_visualization', {'type': 'dashboard', 'dataset_id': dataset, 'title': 'Report', 'reason': 'Check', 'charts': [{'kind': 'scatter', 'x': 'group', 'y': 'x'}]})]}
        error = json.loads(messages[-1]['content'])
        assert error['code'] == 'chart_input_invalid'
        assert any('numeric' in issue for issue in error['issues'])
        return {'tool_calls': [tool('apply_visualization', {'type': 'dashboard', 'dataset_id': dataset, 'title': 'Report', 'reason': 'Categorical breakdown', 'charts': [{'kind': 'bar', 'x': 'group', 'y': 'x'}]})]}
    monkeypatch.setattr(agent, 'provider', provider)
    result = agent.chat({**request(dataset), 'apply_changes': True})
    assert result['proposals'][0]['charts'][0]['kind'] == 'bar'
    assert result['proposals'][0]['execution'] == 'apply'
    assert any(t['summary'].startswith('Rejected') for t in result['tools'])


def test_analysis_preflight_reports_unusable_sparse_inputs(dataset, configured, monkeypatch):
    calls = []
    def provider(messages, *args):
        calls.append(1)
        if len(calls) == 1:
            return {'tool_calls': [tool('validate_analysis', {'dataset_id': dataset, 'config': {'method': 'regression', 'features': ['x'], 'target': 'x'}})]}
        check = json.loads(messages[-1]['content'])
        assert not check['valid'] and any('Target' in value for value in check['errors'])
        return {'content': 'Choose a different target or descriptive statistics.'}
    monkeypatch.setattr(agent, 'provider', provider)
    assert not agent.chat(request(dataset))['analysis_jobs']


def test_long_discovery_can_finish_after_six_rounds(dataset, configured, monkeypatch):
    calls = []
    def provider(messages, *args):
        calls.append(1)
        if len(calls) < 8:
            return {'tool_calls': [tool('dataset_overview', {'dataset_id': dataset})]}
        return {'tool_calls': [tool('apply_visualization', {'type': 'dashboard', 'dataset_id': dataset, 'title': 'Report', 'reason': 'Checked', 'charts': [{'kind': 'bar', 'x': 'group', 'y': 'x'}]})]}
    monkeypatch.setattr(agent, 'provider', provider)
    result = agent.chat({**request(dataset), 'apply_changes': True})
    assert len(calls) == 8 and result['proposals'][0]['execution'] == 'apply'


def test_failed_analysis_can_recover_to_successful_chart_dashboard(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent.jobs, 'get', lambda _: {'id': 'failed-job', 'kind': 'analysis', 'status': 'failed', 'error': 'Insufficient valid rows'})
    responses = iter([
        {'tool_calls': [tool('get_analysis_result', {'job_id': 'failed-job'})]},
        {'tool_calls': [tool('apply_visualization', {'type': 'dashboard', 'dataset_id': dataset, 'title': 'Data overview', 'reason': 'Insufficient rows for the requested model; show valid aggregate charts', 'charts': [{'kind': 'bar', 'x': 'group', 'y': 'x'}]})]},
    ])
    monkeypatch.setattr(agent, 'provider', lambda *args: next(responses))
    result = agent.chat({**request(dataset), 'apply_changes': True, 'context': {'page': 'builder', 'dataset_id': dataset, 'analysis_job_ids': ['failed-job']}, 'continuation_round': 1})
    assert result['proposals'][0]['execution'] == 'apply'
    assert not result['proposals'][0]['analysis_widgets']


def test_recovery_does_not_expose_unknown_exception_text():
    from app.features.agent_support.recovery import recovery
    value = recovery('run_analysis', ValueError('password http://private.invalid token'))
    assert 'private.invalid' not in json.dumps(value) and 'password' not in json.dumps(value)
