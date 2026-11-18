"""Foundational methods share discoverable inputs, jobs and saved artifacts."""
import json
from typing import get_args

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, jobs, storage
from app.analysis import AnalysisConfig
from app.features.analytics.agent_catalog import discover
from app.features.analytics.mcnemar import category_token
from app.features.agent_support.recovery import InputFailure
from app.main import app
from ..support.analysis_jobs import complete


METHODS = ('binomial_test', 'sign_test', 'chi_square_gof', 'poisson_regression')


def config(method):
    common = {'method': method, 'execution_mode': 'exact', 'observation_unit': 'independent'}
    settings = {
        'binomial_test': {'features': ['outcome'], 'positive_category': category_token('yes'),
                          'null_proportion': .4, 'confidence_level': .9, 'test_alternative': 'greater'},
        'sign_test': {'features': ['x'], 'null_median': .25, 'test_alternative': 'two-sided'},
        'chi_square_gof': {'features': ['kind'], 'gof_expected': [
            {'category_token': category_token(label), 'probability': probability}
            for label, probability in [('A', .25), ('B', .5), ('C', .25)]]},
        'poisson_regression': {'features': ['x', 'z'], 'target': 'count', 'confidence_level': .9,
            'algorithm_parameters': {'max_iter': 100, 'tolerance': 1e-8, 'test_size': .2, 'seed': 42}},
    }
    return {**common, **settings[method]}


@pytest.fixture(params=['duckdb', 'polars'])
def workspace(tmp_path, monkeypatch, request):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', request.param)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'foundational.sqlite')
    rng = np.random.default_rng(149)
    x, z = rng.normal(size=(2, 120))
    frame = pd.DataFrame({'x': x, 'z': z, 'count': rng.poisson(np.exp(1 + .3*x - .2*z)),
        'bad_count': np.arange(120) + .5,
        'outcome': ['yes', 'yes', 'no'] * 40, 'kind': ['A', 'B', 'C'] * 40,
        'private_note': ['private-foundational-source-row'] * 120})
    with TestClient(app) as client:
        identifier = storage.save('Foundational workflow', frame)['id']
        yield client, identifier


def test_catalog_exposes_new_methods_and_actual_role_contracts(workspace):
    client, _ = workspace
    response = client.get('/api/analysis-runs/catalog')
    assert response.status_code == 200, response.text
    public = response.json()
    registered = [method for category in public['categories'] for method in category['methods']]
    literals = get_args(AnalysisConfig.model_fields['method'].annotation)
    assert len(registered) == len(set(registered))
    assert set(registered) == set(literals)
    assert set(METHODS) <= set(registered)
    details = discover(METHODS)
    assert details['method_count'] == len(registered)
    for method in METHODS:
        detail = details['details'][method]
        assert detail['parameter_controls'] == public['parameter_controls']['methods'][method]
        assert detail['sample_requirement'] == public['sample_requirements'][method]
    for method in ('binomial_test', 'chi_square_gof'):
        selected = details['details'][method]['selection_contract']
        assert selected['features']['dtype'] == 'scalar categorical'
        assert selected['features']['minimum'] == selected['features']['maximum'] == 1
        assert selected['required_roles'] == []
    sign = details['details']['sign_test']['selection_contract']['features']
    assert sign['dtype'] == 'numeric' and sign['mode'] == 'independent'
    assert details['details']['poisson_regression']['selection_contract']['required_roles'] == ['target']


@pytest.mark.parametrize('method', METHODS)
def test_inputs_execute_and_survive_history_dashboard_and_agent_projection(workspace, method):
    client, identifier = workspace
    payload = config(method)
    availability = client.post(f'/api/datasets/{identifier}/analysis/availability', json={'config': payload})
    assert availability.status_code == 200, availability.text
    available = availability.json()
    assert available['methods'][method]['status'] == 'eligible', available
    assert available['config_issues'] == []
    assert all(available['roles']['features'][name]['status'] == 'eligible' for name in payload['features'])
    if method in {'sign_test', 'poisson_regression'}:
        assert available['roles']['features']['outcome']['status'] == 'unavailable'
    if method == 'poisson_regression':
        assert available['roles']['target']['count']['status'] == 'eligible'
        assert available['roles']['target']['outcome']['status'] == 'unavailable'
    checked = client.post(f'/api/datasets/{identifier}/analysis/validate', json=payload)
    assert checked.status_code == 200 and checked.json()['valid'], checked.text
    # Exercise the real agent submission wrapper as well as HTTP preflight.
    submitted = agent.submit_analysis(agent.AnalysisTool(dataset_id=identifier, config=payload))
    job = complete(client, submitted['id'])
    result = job['result']['analysis']
    assert result['method'] == method and result['source_rows'] == result['used_rows'] == 120
    assert result['parameters']['execution_mode'] == 'exact'
    assert result['tables'] and result['metrics']
    json.dumps(result, allow_nan=False)
    restored = client.get('/api/analysis-runs/' + job['id'])
    assert restored.status_code == 200, restored.text
    assert restored.json()['result']['tables'] == result['tables']
    widget = {'id': method, 'kind': 'analysis', 'datasetId': identifier, 'runId': job['id'],
              'view': 'table', 'tableIndex': 0, 'config': {'kind': 'bar', 'title': method}}
    saved = client.put('/api/dashboards/foundational', json={'name': 'Foundational results', 'widgets': [widget]})
    assert saved.status_code == 200, saved.text
    board = next(item for item in client.get('/api/dashboards').json() if item['id'] == 'foundational')
    assert board['widgets'][0]['runId'] == job['id'] and board['widgets'][0]['tableIndex'] == 0
    summary = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
    assert summary['status'] == 'succeeded' and summary['tables']
    assert summary['automatic_selection'] == result['automatic_selection']
    assert 'plot' not in summary and 'simulation' not in summary
    assert 'private-foundational-source-row' not in json.dumps(summary)
    assert all(table['title'] in {original['title'] for original in result['tables']} for table in summary['tables'])


@pytest.mark.parametrize('method', METHODS)
def test_invalid_inputs_are_explained_without_agent_job_submission(workspace, monkeypatch, method):
    client, identifier = workspace
    updates = {'binomial_test': {'positive_category': category_token('absent')},
               'sign_test': {'features': ['outcome']},
               'chi_square_gof': {'gof_expected': []},
               'poisson_regression': {'target': 'bad_count'}}
    payload = {**config(method), **updates[method]}
    def forbidden(*args, **kwargs):
        raise AssertionError('Invalid inputs must not submit an analysis job')
    monkeypatch.setattr(jobs, 'submit', forbidden)
    checked = client.post(f'/api/datasets/{identifier}/analysis/validate', json=payload)
    assert checked.status_code == 200, checked.text
    assert not checked.json()['valid'] and checked.json()['errors']
    with pytest.raises(InputFailure) as error:
        agent.submit_analysis(agent.AnalysisTool(dataset_id=identifier, config=payload))
    assert error.value.code == 'analysis_input_invalid'
    assert error.value.validation['valid'] is False
    assert error.value.validation['errors']


@pytest.mark.parametrize('method', ['binomial_test', 'chi_square_gof'])
def test_categorical_discovery_retains_tokens_until_settings_are_complete(workspace, method):
    client, identifier = workspace
    payload = config(method)
    payload.pop('positive_category' if method == 'binomial_test' else 'gof_expected')
    response = client.post(f'/api/datasets/{identifier}/analysis/validate', json=payload)
    assert response.status_code == 200, response.text
    checked = response.json()
    assert not checked['valid'] and checked['errors']
    expected = ['yes', 'no'] if method == 'binomial_test' else ['A', 'B', 'C']
    assert {level['token'] for level in checked['category_levels']} == {category_token(value) for value in expected}


@pytest.mark.parametrize('method', ['binomial_test', 'chi_square_gof'])
def test_recommendation_preserves_the_outcome_bound_to_a_configured_hypothesis(workspace, method):
    from app.features.analytics.feature_candidates import recommend
    client, identifier = workspace
    request = AnalysisConfig(**config(method))
    original = request.model_dump()
    result = recommend(identifier, request)
    assert result['selected'] == request.features
    assert request.model_dump() == original
    response = client.post(f'/api/datasets/{identifier}/analysis/validate',
                           json={**original, 'features': result['selected']})
    assert response.status_code == 200 and response.json()['valid'], response.text


@pytest.mark.parametrize(('method', 'invalid_feature'), [('binomial_test', 'kind'), ('chi_square_gof', 'x')])
def test_invalid_configured_outcome_never_rebinds_the_hypothesis_to_another_column(workspace, method, invalid_feature):
    from app.features.analytics.feature_candidates import recommend
    _, identifier = workspace
    request = AnalysisConfig(**{**config(method), 'features': [invalid_feature]})
    original = request.model_dump()
    result = recommend(identifier, request)
    # Other suitable columns exist, but the configured null belongs to the
    # chosen outcome; a different variable requires an explicit user decision.
    assert any(candidate['eligible'] for candidate in result['candidates'])
    assert result['selected'] == [] and result['warnings']
    assert request.model_dump() == original
