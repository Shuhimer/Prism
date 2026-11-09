"""Analysis selection boundaries: filtered preflight, authorization and paired recovery.

Scripted providers verify tool contracts and recovery data, not model judgment quality.
"""
import json
import time

import pandas as pd
import pytest
from fastapi import HTTPException

from app import agent, storage
from app.features.agent_support.analysis_validation import assess
from app.features.agent_support.recovery import InputFailure
from ..support.agent import configured, request, tool


def test_filtered_run_preflight_rejects_small_population_and_preserves_context_filters(
        tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'filtered.sqlite3')
    identifier = storage.save('filtered regression', pd.DataFrame({
        'x': [float(i) for i in range(40)],
        'y': [float(i * 2) for i in range(40)],
        'cohort': ['small'] * 2 + ['large'] * 38,
    }))['id']
    submitted = []
    monkeypatch.setattr(agent.jobs, 'submit', lambda *args: submitted.append(args))
    condition = {'column': 'cohort', 'operator': 'in', 'values': ['small']}
    phases = []

    def provider(messages, *args):
        receipts = [json.loads(item['content']) for item in messages if item['role'] == 'tool']
        if not phases:
            phases.append('filtered')
            return {'tool_calls': [tool('run_analysis', {
                'dataset_id': identifier,
                'config': {'method': 'regression', 'features': ['x'], 'target': 'y'},
                'filters': [condition],
            })]}
        if len(phases) == 1:
            failure = receipts[-1]
            assert failure['code'] == 'analysis_input_invalid', failure
            assert failure['validation']['valid'] is False, failure
            assert failure['validation']['scope_note'].startswith('Input preflight within supplied'), failure
            assert failure['validation']['valid_rows'] == 2, failure
            phases.append('drop-filter-attempt')
            return {'tool_calls': [tool('run_analysis', {
                'dataset_id': identifier,
                'config': {'method': 'regression', 'features': ['x'], 'target': 'y'},
            })]}
        assert 'error' in receipts[-1], receipts[-1]
        return {'content': 'The filtered population is too small; preserve the current filter.'}

    monkeypatch.setattr(agent, 'provider', provider)
    body = request(identifier)
    body['context']['filters'] = [condition]
    reply = agent.chat(body)
    assert phases == ['filtered', 'drop-filter-attempt']
    assert submitted == [] and reply['analysis_jobs'] == []
    assert any('Rejected' in item['summary'] for item in reply['tools'])


@pytest.mark.parametrize('helper', ['validate', 'run'])
def test_all_columns_authorization_404_propagates_before_source_or_submit(
        tmp_path, monkeypatch, helper):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'denied.sqlite3')
    from app.agent import AnalysisExecutionTool, submit_analysis

    args = AnalysisExecutionTool.model_validate({
        'dataset_id': 'unauthorized-dataset',
        'config': {'method': 'descriptive'},
        'feature_selection': 'all_columns',
    })
    def denied(_identifier):
        raise HTTPException(404, 'Not found')
    monkeypatch.setattr(storage, 'get', denied)
    monkeypatch.setattr(agent.engine, 'source', lambda *_: pytest.fail('unauthorized source opened'))
    monkeypatch.setattr(agent.jobs, 'submit', lambda *_: pytest.fail('unauthorized analysis queued'))
    with pytest.raises(HTTPException) as error:
        assess(args) if helper == 'validate' else submit_analysis(args)
    assert error.value.status_code == 404


def test_mcnemar_missing_state_retains_levels_and_same_turn_retry_succeeds(
        tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'mcnemar.sqlite3')
    identifier = storage.save('matched outcomes', pd.DataFrame({
        'before': ['no'] * 10 + ['yes'] * 10,
        'after': ['no'] * 7 + ['yes'] * 3 + ['no'] * 4 + ['yes'] * 6,
    }))['id']
    phases = []
    job_ids = []

    def provider(messages, *args):
        receipts = [json.loads(item['content']) for item in messages if item['role'] == 'tool']
        if not phases:
            phases.append('missing-token')
            return {'tool_calls': [tool('run_analysis', {
                'dataset_id': identifier,
                'config': {'method': 'mcnemar', 'features': ['before', 'after']},
            })]}
        if len(phases) == 1:
            failure = receipts[-1]
            assert failure['code'] == 'analysis_input_invalid', failure
            validation = failure['validation']
            assert validation['valid'] is False and len(validation['category_levels']) == 2, failure
            yes = next(level for level in validation['category_levels']
                       if json.loads(level['token'])[1] == 'yes')
            assert json.loads(yes['token'])[0] == 'string'
            phases.append('retry-with-user-state')
            return {'tool_calls': [tool('run_analysis', {
                'dataset_id': identifier,
                'config': {'method': 'mcnemar', 'features': ['before', 'after'],
                           'positive_category': yes['token']},
            })]}
        result = receipts[-1]
        assert result.get('method') == 'mcnemar' and result.get('id'), result
        job_ids.append(result['id'])
        return {'content': 'Submitted the paired analysis using the requested positive state.'}

    monkeypatch.setattr(agent, 'provider', provider)
    body = request(identifier)
    body['message'] = 'Compare matched before and after outcomes; use yes as the positive state.'
    reply = agent.chat(body)
    assert phases == ['missing-token', 'retry-with-user-state']
    assert len(job_ids) == 1 and reply['analysis_jobs'][0]['id'] == job_ids[0]
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        job = agent.jobs.get(job_ids[0])
        if job['status'] in {'succeeded', 'failed', 'cancelled'}:
            break
        time.sleep(.05)
    assert job['status'] == 'succeeded', job
    assert job['result']['analysis']['method'] == 'mcnemar'
    assert job['result']['analysis']['used_rows'] == 20
