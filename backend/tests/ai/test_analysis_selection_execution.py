"""Real analysis jobs and dashboard handoff after scripted model selection."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.analysis_model_review.cases import frame, request as method_request
from tools.analysis_model_review.checks import _adapt_features
from app import agent, storage
from ..support.agent import configured, request, tool


@pytest.mark.parametrize('method', [
    'normality', 'anova', 'regression', 'logistic_classification', 'knn_regression',
    'mcnemar', 'arima', 'ruptures', 'linear_programming', 'kaplan_meier', 'cox_ph',
])
def test_selected_analysis_executes_and_can_be_attached_to_dashboard(tmp_path, monkeypatch, configured, method):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'execution.sqlite3')
    identifier = storage.save('analysis execution', frame(1))['id']
    spec = method_request(method)
    selected_spec = []
    phases = []
    def provider(messages, *args):
        receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
        phase = len(phases)
        phases.append(phase)
        if phase == 0:
            return {'tool_calls': [tool('analysis_catalog', {'methods': [method]})]}
        assert 'error' not in receipts[-1], receipts[-1]
        if phase == 1:
            return {'tool_calls': [tool('dataset_metadata', {'dataset_id': identifier, 'limit': 32})]}
        if phase == 2:
            return {'tool_calls': [tool('recommend_analysis_features', {'dataset_id': identifier, 'config': spec.model_dump()})]}
        if phase == 3:
            selected_spec.append(_adapt_features(spec, receipts[-1]['selected']))
            return {'tool_calls': [tool('validate_analysis', {'dataset_id': identifier, 'config': selected_spec[0].model_dump()})]}
        assert receipts[-1]['valid'], receipts[-1]
        return {'tool_calls': [tool('run_analysis', {'dataset_id': identifier, 'config': selected_spec[0].model_dump()})]}
    monkeypatch.setattr(agent, 'provider', provider)
    body = {**request(identifier), 'apply_changes': True, 'continue_analysis': True}
    first = agent.chat(body)
    job_id = first['continuation']['job_ids'][0]
    deadline = time.monotonic() + 40
    while True:
        job = agent.jobs.get(job_id)
        if job['status'] in {'succeeded', 'failed'} or time.monotonic() >= deadline:
            break
        time.sleep(.02)
    assert job['status'] == 'succeeded', job
    phases.clear()
    def resume(messages, *args):
        if not phases:
            phases.append(True)
            return {'tool_calls': [tool('get_analysis_result', {'job_id': job_id})]}
        receipt = json.loads(messages[-1]['content'])
        assert receipt['status'] == 'succeeded' and receipt['method'] == method, receipt
        assert receipt['dataset_id'] == identifier
        assert receipt.get('metrics') or receipt.get('tables') or receipt.get('column_results') or receipt.get('series_cohort'), receipt
        return {'tool_calls': [tool('apply_visualization', {
            'type': 'dashboard', 'dataset_id': identifier, 'title': 'Verified analysis',
            'reason': 'Computed analysis result', 'analysis_widgets': [{'job_id': job_id, 'title': method}],
        })]}
    monkeypatch.setattr(agent, 'provider', resume)
    final = agent.chat({**body, 'continuation_round': 1,
                        'context': {**body['context'], 'analysis_job_ids': [job_id]}})
    assert final['proposals'][0]['execution'] == 'apply'
    assert final['proposals'][0]['analysis_widgets'][0]['job_id'] == job_id
