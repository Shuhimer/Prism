"""C02 public preflight and assistant discovery preserve paired state semantics."""
import copy
import json
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool


@pytest.fixture
def paired_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'paired-tools.sqlite3')
    frame = pd.DataFrame({
        'before': ['no'] * 5 + ['yes'] * 15 + ['incomplete third state'],
        'after': ['no'] * 4 + ['yes'] + ['no'] * 9 + ['yes'] * 6 + [None],
        'before_code': [0] * 5 + [42] * 15 + [99],
        'after_code': [0] * 4 + [42] + [0] * 9 + [42] * 6 + [None],
    })
    with TestClient(app) as client:
        identifier = storage.save('matched state transitions', frame)['id']
        yield client, identifier


def discover(client, dataset, features=('before', 'after')):
    response = client.post(f'/api/datasets/{dataset}/analysis/validate', json={
        'method': 'mcnemar', 'features': list(features)})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['valid'] is False and result['valid_rows'] == 20
    assert len(result['category_levels']) == 2
    return result


def positive_token(levels, value):
    return next(level['token'] for level in levels if json.loads(level['token'])[1] == value)


def test_public_paired_preflight_discovers_only_complete_pair_levels(paired_client):
    client, dataset = paired_client
    discovered = discover(client, dataset)
    token = positive_token(discovered['category_levels'], 'yes')
    response = client.post(f'/api/datasets/{dataset}/analysis/validate', json={
        'method': 'mcnemar', 'features': ['before', 'after'], 'positive_category': token})
    assert response.status_code == 200 and response.json()['valid'], response.text
    coded = discover(client, dataset, ('before_code', 'after_code'))
    coded_token = positive_token(coded['category_levels'], '42')
    assert coded_token != token
    result = client.post(f'/api/datasets/{dataset}/analysis/validate', json={
        'method': 'mcnemar', 'features': ['before_code', 'after_code'],
        'positive_category': coded_token}).json()
    assert result['valid'], result


@pytest.mark.parametrize('token', ['yes', '["string","unknown"]', '["number","yes"]', '["number","Infinity"]'])
def test_public_paired_preflight_rejects_unminted_state_tokens(paired_client, token):
    client, dataset = paired_client
    response = client.post(f'/api/datasets/{dataset}/analysis/validate', json={
        'method': 'mcnemar', 'features': ['before', 'after'], 'positive_category': token})
    assert response.status_code == 200, response.text
    value = response.json()
    assert value['valid'] is False and value['valid_rows'] == 20
    assert len(value['category_levels']) == 2


def test_assistant_discovers_state_then_validates_explicit_user_choice(paired_client, configured, monkeypatch):
    client, dataset = paired_client
    captured = {}
    def provider(messages, tools, deadline):
        captured['schema'] = copy.deepcopy(tools)
        receipts = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
        captured['receipts'] = receipts
        if 'discover' not in receipts:
            return {'tool_calls': [tool('analysis_catalog', {}, 'catalog'),
                                  tool('validate_analysis', {'dataset_id': dataset, 'config': {
                                      'method': 'mcnemar', 'features': ['before', 'after']}}, 'discover')]}
        if 'validate' not in receipts:
            discovered = receipts['discover']
            assert discovered['valid'] is False and discovered['valid_rows'] == 20
            token = positive_token(discovered['category_levels'], 'yes')
            return {'tool_calls': [tool('validate_analysis', {'dataset_id': dataset, 'config': {
                'method': 'mcnemar', 'features': ['before', 'after'], 'positive_category': token}}, 'validate')]}
        return {'content': 'Validated yes as the requested positive state.'}
    monkeypatch.setattr(agent, 'provider', provider)
    body = request(dataset)
    body['message'] = 'Compare matched before/after outcomes. Use yes as the positive state.'
    reply = agent.chat(body)
    assert captured['receipts']['validate']['valid']
    assert any('mcnemar' in c['methods'] for c in captured['receipts']['catalog']['categories'])
    schema = next(s for s in captured['schema'] if s['function']['name'] == 'validate_analysis')
    assert 'positive_category' in json.dumps(schema)
    assert not any(t['summary'].startswith('Rejected') for t in reply['tools'])


@pytest.mark.parametrize('method', ['chi_square', 'mcnemar'])
def test_assistant_run_analysis_submits_real_text_category_job(paired_client, configured, monkeypatch, method):
    client, dataset = paired_client
    discovered = discover(client, dataset)
    config = {'method': method, 'features': ['before', 'after']}
    if method == 'mcnemar':
        config['positive_category'] = positive_token(discovered['category_levels'], 'yes')
    captured = {}
    def provider(messages, tools, deadline):
        receipts = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
        if not receipts:
            return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
        captured['receipt'] = receipts[-1]
        return {'content': 'Submitted the requested categorical analysis.'}
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat(request(dataset))
    receipt = captured['receipt']
    assert receipt.get('method') == method and receipt.get('id'), receipt
    assert not any(t['summary'].startswith('Rejected') for t in reply['tools'])
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        response = client.get('/api/jobs/' + receipt['id'])
        assert response.status_code == 200, response.text
        job = response.json()
        if job['status'] == 'succeeded':
            assert job['result']['analysis']['method'] == method
            assert job['result']['analysis']['used_rows'] == 20
            break
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    else:
        pytest.fail('Assistant categorical job did not complete')
    def read_provider(messages, tools, deadline):
        receipts = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
        if not receipts:
            return {'tool_calls': [tool('get_analysis_result', {'job_id': receipt['id']}, 'result')]}
        captured['summary'] = receipts[-1]
        return {'content': 'Read computed aggregate counts.'}
    monkeypatch.setattr(agent, 'provider', read_provider)
    agent.chat(request(dataset))
    summary = captured['summary']
    assert 'plot' not in summary and len(summary['tables']) == 2
    assert summary['table_summary']['row_limit'] == 40
    if method == 'chi_square':
        assert [t['title'] for t in summary['tables']] == ['Observed counts', 'Expected counts']
        assert sum(r['value'] for r in summary['tables'][0]['rows']) == 20
        assert summary['table_summary']['omitted_tables'] == 2
    else:
        assert summary['tables'][0]['rows'][0]['b'] == 1
        assert summary['tables'][0]['rows'][0]['c'] == 9
        assert summary['tables'][0]['rows'][0]['proportion_difference'] == pytest.approx(-.4)
        assert summary['tables'][1]['title'] == 'Transition counts'
        assert sum(r['count'] for r in summary['tables'][1]['rows']) == 20
    assert 'incomplete third state' not in json.dumps(summary['tables'])


def test_analysis_recovery_uses_method_roles_and_preserves_numeric_guard(paired_client):
    from app.features.agent_support.recovery import recovery
    hint = recovery('run_analysis', ValueError('invalid categorical roles'))['recovery']
    assert 'analysis_catalog.input_roles' in hint and 'positive_category' in hint
    assert 'other methods require suitable numeric features' not in hint
    _, dataset = paired_client
    from app.features.agent_support.recovery import InputFailure
    with pytest.raises(InputFailure) as invalid:
        agent.submit_analysis(agent.AnalysisTool(dataset_id=dataset, config={
            'method': 'kmeans', 'features': ['before', 'after']}))
    assert invalid.value.code == 'analysis_input_invalid'
    assert invalid.value.validation['valid'] is False
    assert any('numeric' in message.lower() for message in invalid.value.validation['errors'])


def test_actual_large_chi_square_summary_discloses_cell_truncation(paired_client):
    client, _ = paired_client
    dataset = storage.save('bounded aggregate cells', pd.DataFrame({
        'a': [str(i) for i in range(20) for j in range(20)],
        'b': [str(j) for i in range(20) for j in range(20)],
    }))['id']
    submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
        'method': 'chi_square', 'features': ['a', 'b']})
    assert submitted.status_code == 202, submitted.text
    identifier = submitted.json()['id']
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        if job['status'] == 'succeeded':
            break
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    else:
        pytest.fail('Large contingency summary did not finish')
    summary = agent.analysis_result(agent.AnalysisResultTool(job_id=identifier))
    assert len(summary['tables']) == 2
    assert all(len(table['rows']) == 40 for table in summary['tables'])
    receipt = summary['table_summary']
    assert receipt['source_tables'] == 4 and receipt['omitted_tables'] == 2
    assert all(t['source_rows'] == 400 and t['returned_rows'] == 40 and t['rows_truncated'] for t in receipt['tables'])
