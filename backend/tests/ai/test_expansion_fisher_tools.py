"""C03 actual Fisher tool submission distinguishes full and explicit cohorts."""
import json
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool


@pytest.fixture
def fisher_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'fisher-tools.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('independent categorical population', pd.DataFrame({
            'row': ['r0'] * 5000 + ['r1'] * 5000 + [None, 'r0'],
            'column': ['c0'] * 2500 + ['c1'] * 2500 + ['c0'] * 2500 + ['c1'] * 2500 + ['c0', None],
        }))['id']
        yield client, dataset


def finished(client, identifier):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        response = client.get('/api/jobs/' + identifier)
        assert response.status_code == 200, response.text
        job = response.json()
        if job['status'] == 'succeeded':
            return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('Fisher tool job did not complete within its solver budget')


def test_actual_provider_full_and_cohort_fisher_submission_and_summary(fisher_client, configured, monkeypatch):
    client, dataset = fisher_client
    captured = {}
    configs = {
        'full': {'method': 'fisher_exact', 'features': ['row', 'column'], 'confidence_level': .9},
        'cohort': {'method': 'fisher_exact', 'features': ['row', 'column'],
                   'execution_mode': 'sample', 'sample_size': 120, 'confidence_level': .99},
    }
    def provider(messages, tools, deadline):
        results = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
        if not results:
            return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': config}, key)
                                   for key, config in configs.items()]}
        captured['submitted'] = results
        return {'content': 'Submitted full-population and explicitly requested cohort analyses.'}
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat({**request(dataset), 'message': 'Run full Fisher and an explicit uniform 120-pair sample.'})
    assert not any(t['summary'].startswith('Rejected') for t in reply['tools'])
    jobs = {key: finished(client, result['id']) for key, result in captured['submitted'].items()}
    full = jobs['full']['result']['analysis']
    cohort = jobs['cohort']['result']['analysis']
    assert full['used_rows'] == 10000 and cohort['used_rows'] == 120
    assert full['inference']['p_value'] == pytest.approx(1.)
    assert full['inference']['effect_status'] == 'unavailable_budget'
    assert full['inference']['conditional_odds_ratio'] is None
    assert full['inference']['ci_lower'] is None and full['inference']['ci_upper'] is None
    assert cohort['inference']['sampled'] is True
    assert cohort['automatic_selection']['eligible_rows'] == 10000
    assert cohort['automatic_selection']['selected_rows'] == 120
    assert cohort['automatic_selection']['excluded_invalid_rows'] == 2
    assert cohort['automatic_selection']['unselected_eligible_rows'] == 9880
    assert cohort['inference']['confidence_level'] == .99
    def read_provider(messages, tools, deadline):
        results = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
        if not results:
            return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, key)
                                   for key, job in jobs.items()]}
        captured['summaries'] = results
        return {'content': 'Read actual counts, confidence choices and component availability.'}
    monkeypatch.setattr(agent, 'provider', read_provider)
    agent.chat(request(dataset))
    for key, original in [('full', full), ('cohort', cohort)]:
        summary = captured['summaries'][key]
        assert summary['inference'] == original['inference']
        assert len(summary['tables']) == 2 and 'plot' not in summary
        assert summary['automatic_selection'] == original['automatic_selection']
    assert captured['summaries']['full']['inference']['effect_status'] == 'unavailable_budget'
    # Existing numeric methods remain outside the aggregate categorical registry.
    from app.features.agent_support.recovery import InputFailure
    with pytest.raises(InputFailure) as invalid:
        agent.submit_analysis(agent.AnalysisTool(dataset_id=dataset, config={
            'method': 'kmeans', 'features': ['row', 'column']}))
    assert invalid.value.code == 'analysis_input_invalid'
    assert invalid.value.validation['valid'] is False
    assert any('numeric' in message.lower() for message in invalid.value.validation['errors'])
