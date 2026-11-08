"""C04 numeric model tool results admit component aggregates, never allocations."""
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


@pytest.fixture
def mixture_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'mixture-tools.sqlite3')
    rng = np.random.default_rng(42)
    frame = pd.DataFrame(rng.normal(size=(300, 10)), columns=[f'x{i}' for i in range(10)])
    frame.loc[300] = np.nan
    frame['unselected_context'] = None
    with TestClient(app) as client:
        dataset = storage.save('mixture source', frame)['id']
        yield client, dataset


def wait_for_result(client, identifier):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        if job['status'] == 'succeeded':
            return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('Bounded mixture analysis did not finish')


def test_actual_gmm_provider_submission_and_private_allocation_exclusion(mixture_client, configured, monkeypatch):
    client, dataset = mixture_client
    config = {'method': 'gaussian_mixture', 'features': [f'x{i}' for i in range(10)],
              'target': 'unselected_context', 'group': 'unselected_context', 'order_column': 'unselected_context',
              'hyperparameters': {'mixture_components': 8, 'covariance_type': 'full',
                                  'gmm_n_init': 3, 'max_iter': 1000}}
    checked = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config)
    assert checked.status_code == 200 and checked.json()['valid'], checked.text
    captured = {}
    def provider(messages, tools, deadline):
        results = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
        if not results:
            return {'tool_calls': [tool('analysis_catalog', {}, 'catalog'),
                                  tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
        captured['submitted'] = results
        return {'content': 'Submitted bounded probabilistic clustering.'}
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat(request(dataset))
    assert not any(t['summary'].startswith('Rejected') for t in reply['tools'])
    assert any('gaussian_mixture' in c['methods'] for c in captured['submitted']['catalog']['categories'])
    job = wait_for_result(client, captured['submitted']['run']['id'])
    result = job['result']['analysis']
    assert result['source_rows'] == 301
    assert 8 <= result['used_rows'] < 300
    assert result['automatic_selection']['eligible_rows'] == 300
    assert result['automatic_selection']['selected_rows'] == result['used_rows']
    assert result['automatic_selection']['excluded_invalid_rows'] == 1
    assert result['mixture_model']['likelihood_space'] == 'standardized selected complete rows'
    assert result['mixture_model']['fitted_rows'] == result['used_rows']
    original = copy.deepcopy(result['mixture_model'])
    # Fault injection proves neither table naming nor unknown nested fields grants
    # access to per-observation allocations through assistant summaries.
    result['mixture_model']['responsibilities'] = ['private allocation']
    result['mixture_model']['scaler']['private_sql'] = 'private allocation'
    result['tables'].insert(0, {'title': 'Component weights', 'columns': ['assignment'],
                              'rows': [{'assignment': 'private allocation'}]})
    monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: job)
    def read_provider(messages, tools, deadline):
        results = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
        if not results:
            return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'result')]}
        captured['summary'] = results['result']
        return {'content': 'Read fitted component aggregates.'}
    monkeypatch.setattr(agent, 'provider', read_provider)
    agent.chat(request(dataset))
    summary = captured['summary']
    assert summary['mixture_model'] == original
    assert summary['tables'] == [] and 'plot' not in summary
    assert 'private allocation' not in json.dumps(summary)
    assert 'gaussian_mixture' not in __import__(
        'app.features.analytics.aggregate_handlers', fromlist=['AGGREGATE_METHODS']).AGGREGATE_METHODS


@pytest.mark.parametrize('override', [
    {'persist_model': True}, {'tuning': {'enabled': True}},
    {'scenario_run_id': 'never-look-up-this-run', 'scenario': {'values': {'x0': 0}}},
])
def test_gmm_public_rejects_unsupported_prediction_paths_before_lookup(mixture_client, override):
    client, dataset = mixture_client
    response = client.post(f'/api/datasets/{dataset}/analysis', json={
        'method': 'gaussian_mixture', 'features': ['x0'], **override})
    assert response.status_code == 422, response.text
    assert 'not found' not in response.text.lower()


def test_gmm_exact_budget_and_preflight_do_not_fit(mixture_client, monkeypatch):
    from sklearn.mixture import GaussianMixture
    client, dataset = mixture_client
    def no_fit(*args, **kwargs):
        pytest.fail('Preflight and an over-budget exact request must not fit')
    monkeypatch.setattr(GaussianMixture, 'fit', no_fit)
    config = {'method': 'gaussian_mixture', 'features': [f'x{i}' for i in range(10)],
              'execution_mode': 'exact', 'hyperparameters': {
                  'mixture_components': 8, 'covariance_type': 'full', 'gmm_n_init': 3, 'max_iter': 1000}}
    checked = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config)
    assert checked.status_code == 200 and checked.json()['valid'] is False, checked.text
    rejected = client.post(f'/api/datasets/{dataset}/analysis', json=config)
    assert rejected.status_code == 422, rejected.text
