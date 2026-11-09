"""Agent selection tools run real metadata, recommendation and preflight code."""
import json

import pandas as pd
import pytest

from app import agent, storage
from ..support.agent import configured, request, tool


def test_descriptive_recommendations_page_all_columns(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'wide.sqlite3')
    identifier = storage.save('wide measures', pd.DataFrame({
        f'measure_{index:03}': [float(row + index) for row in range(40)]
        for index in range(97)
    }))['id']
    pages = []

    def provider(messages, *args):
        receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
        if receipts and len(receipts) > len(pages):
            page = receipts[-1]
            assert 'error' not in page, page
            pages.append(page)
            if page['next_offset'] is None:
                return {'content': 'All recommended columns discovered.'}
        offset = pages[-1]['next_offset'] if pages else 0
        return {'tool_calls': [tool('recommend_analysis_features', {
            'dataset_id': identifier, 'config': {'method': 'descriptive'}, 'offset': offset,
        })]}

    monkeypatch.setattr(agent, 'provider', provider)
    agent.chat(request(identifier))
    selected = [name for page in pages for name in page['selected']]
    assert len(selected) == len(set(selected)) == 97
    assert set(selected) == {f'measure_{index:03}' for index in range(97)}
    assert all(page['total_recommended'] == page['total_candidates'] == 97 for page in pages)
    assert all(len(page['selected']) <= 32 and len(page['candidates']) <= 32 for page in pages)


@pytest.mark.parametrize('config', [
    {'method': 'regression', 'features': ['x'], 'target': 'x'},
    {'method': 'pca', 'features': ['x'], 'hyperparameters': {'pca_components': 2}},
    {'method': 'knn_regression', 'features': ['x'], 'target': 'y', 'algorithm_parameters': {'neighbors': 100}},
    {'method': 'knn_regression', 'features': ['x'], 'target': 'y', 'algorithm_parameters': {'neighbors': 200}},
])
def test_run_analysis_rejects_invalid_inputs_before_job_submission(tmp_path, monkeypatch, configured, config):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'submission.sqlite3')
    identifier = storage.save('measures', pd.DataFrame({'x': [float(n) for n in range(40)],
                                                      'y': [float(n % 7) for n in range(40)]}))['id']
    submitted = []
    def submit(*args):
        submitted.append(args)
        return {'id': 'must-not-queue', 'kind': 'analysis', 'status': 'queued'}
    monkeypatch.setattr(agent.jobs, 'submit', submit)
    calls = []
    def provider(messages, *args):
        if not calls:
            calls.append(True)
            return {'tool_calls': [tool('run_analysis', {'dataset_id': identifier, 'config': config})]}
        result = json.loads(messages[-1]['content'])
        assert result['code'] == 'analysis_input_invalid', result
        assert result['validation']['valid'] is False and result['validation']['errors']
        return {'content': 'Correct the model inputs before submitting.'}
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat(request(identifier))
    assert submitted == [] and reply['analysis_jobs'] == []


@pytest.mark.parametrize(('method', 'required'), [
    ('normality', []), ('anova', ['group']), ('regression', ['target']),
    ('knn_regression', ['target']), ('mixed_effects', ['target', 'group']),
    ('arima', ['order_column']), ('ruptures', ['order_column']),
    ('kaplan_meier', ['target', 'event_column']), ('cox_ph', ['target', 'event_column']),
])
def test_discovery_exposes_unambiguous_selection_roles(method, required):
    from app.features.analytics.agent_catalog import discover
    detail = discover([method])['details'][method]['selection_contract']
    assert detail['required_roles'] == required
    assert set(detail['role_types']) == set(required)
    assert 'minimum' in detail['features'] and 'maximum' in detail['features']


def test_discovery_selection_contracts_cover_all_methods():
    from app.features.analytics.agent_catalog import discover
    from app.features.analytics.methodology import CATEGORIES
    methods = [method for category in CATEGORIES for method in category['methods']]
    for start in range(0, len(methods), 8):
        details = discover(methods[start:start + 8])['details']
        assert all(isinstance(entry['selection_contract']['required_roles'], list) for entry in details.values())


@pytest.mark.parametrize(('method', 'missing'), [
    ('regression', ['target']), ('anova', ['group']), ('arima', ['order_column']),
    ('kaplan_meier', ['target', 'event_column']), ('mixed_effects', ['target', 'group']),
])
def test_recommendations_require_semantic_roles_before_selecting(tmp_path, monkeypatch, configured, method, missing):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'roles.sqlite3')
    identifier = storage.save('measurements', pd.DataFrame({'x': [float(n) for n in range(100)],
                                                         'y': [float(n % 7) for n in range(100)]}))['id']
    seen = []

    def provider(messages, *args):
        if not seen:
            seen.append(True)
            return {'tool_calls': [tool('recommend_analysis_features', {
                'dataset_id': identifier, 'config': {'method': method},
            })]}
        result = json.loads(messages[-1]['content'])
        assert result['missing_roles'] == missing
        assert result['roles_complete'] is False
        assert result['selected'] == [] and result['total_recommended'] == 0
        return {'content': 'Choose the outcome or order from the analysis goal first.'}

    monkeypatch.setattr(agent, 'provider', provider)
    agent.chat(request(identifier))
