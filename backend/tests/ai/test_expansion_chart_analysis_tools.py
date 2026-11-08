"""C01 assistant contracts use the same categorical roles as direct execution."""
import copy
import json

import pandas as pd
import pytest

from app import agent, storage
from app.charts import ChartConfig
from ..support.agent import configured, request, tool


@pytest.fixture
def categorical_dataset(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'tools.sqlite3')
    return storage.save('categorical roles', pd.DataFrame({
        'category': ['A'] * 15 + ['B'] * 15 + [None],
        'code': [1] * 8 + [7] * 5 + [42] * 2 + [1] * 2 + [7] * 6 + [42] * 7 + [1],
        'measure': list(range(31)),
    }))['id']


def exchange(monkeypatch, dataset, calls):
    captured = {}
    def provider(messages, tools, deadline):
        captured['schemas'] = copy.deepcopy(tools)
        if not captured.get('called'):
            captured['called'] = True
            return {'tool_calls': calls}
        captured['results'] = {m['tool_call_id']: json.loads(m['content'])
                               for m in messages if m['role'] == 'tool'}
        return {'content': 'Validated the supplied roles.'}
    monkeypatch.setattr(agent, 'provider', provider)
    captured['reply'] = agent.chat(request(dataset))
    return captured


def test_text_model_catalog_and_categorical_preflight(categorical_dataset, configured, monkeypatch):
    dataset = categorical_dataset
    result = exchange(monkeypatch, dataset, [
        tool('analysis_catalog', {}, 'catalog'),
        tool('chart_catalog', {}, 'charts'),
        tool('validate_analysis', {'dataset_id': dataset, 'config': {
            'method': 'chi_square', 'features': ['category', 'code']}}, 'check'),
    ])
    assert result['results']['check']['valid'], result['results']['check']
    assert result['results']['check']['valid_rows'] == 30
    assert any('chi_square' in c['methods'] for c in result['results']['catalog']['categories'])
    assert any(c['kind'] == 'ecdf' for c in result['results']['charts']['charts'])
    schema = next(t for t in result['schemas'] if t['function']['name'] == 'validate_analysis')
    assert 'chi_square' in json.dumps(schema)
    assert all(not t['summary'].startswith('Rejected') for t in result['reply']['tools'])
    # Assistant chart validation must accept measured y without a synthetic x role.
    agent.validate_chart(dataset, ChartConfig(kind='ecdf', y='measure', group='category'))


@pytest.mark.parametrize('override', [
    {'features': []}, {'features': ['category']},
    {'features': ['category', 'category']},
    {'features': ['category', 'code', 'measure']},
    {'execution_mode': 'sample'}, {'execution_mode': 'latest'},
    {'persist_model': True}, {'tuning': {'enabled': True}},
])
def test_text_model_rejects_invalid_categorical_contract(categorical_dataset, configured, monkeypatch, override):
    config = {'method': 'chi_square', 'features': ['category', 'code'], **override}
    result = exchange(monkeypatch, categorical_dataset, [tool('validate_analysis', {
        'dataset_id': categorical_dataset, 'config': config}, 'check')])
    check = result['results']['check']
    assert check.get('valid') is False or 'error' in check, check
