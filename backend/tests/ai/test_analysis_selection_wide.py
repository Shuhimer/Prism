"""A full wide-schema request must fit the bounded agent action budget."""
import json

import pandas as pd
import pytest

from app import agent, storage
from ..support.agent import configured, request, tool


@pytest.mark.parametrize('long_names', [False, True])
def test_all_300_columns_can_be_selected_validated_and_submitted(tmp_path, monkeypatch, configured, long_names):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'wide-budget.sqlite3')
    names = [('측정값_' * 30 if long_names else '') + f'measure_{n:03}' for n in range(300)]
    identifier = storage.save('wide source', pd.DataFrame({name: [float(n) for n in range(40)] for name in names}))['id']
    submitted = []
    def submit(kind, function, dataset, config, filters):
        submitted.append(config)
        return {'id': 'wide-analysis', 'kind': kind, 'status': 'queued'}
    monkeypatch.setattr(agent.jobs, 'submit', submit)
    calls = []
    selected = []
    last_tool = []
    selection_mode = []
    def invoke(name, arguments):
        last_tool[:] = [name]
        return {'tool_calls': [tool(name, arguments)]}
    def provider(messages, *args):
        phase = len(calls)
        calls.append(phase)
        if phase == 0:
            return invoke('dataset_metadata', {'dataset_id': identifier, 'limit': 32})
        if phase == 1:
            return invoke('analysis_catalog', {'methods': ['descriptive']})
        receipt = json.loads([message for message in messages if message['role'] == 'tool'][-1]['content'])
        assert 'error' not in receipt, receipt
        if last_tool[0] == 'analysis_catalog':
            modes = receipt['details']['descriptive']['selection_contract']['features'].get('selection_modes', [])
            if 'all_columns' in modes:
                selection_mode[:] = ['all_columns']
                return invoke('validate_analysis', {'dataset_id': identifier, 'config': {'method': 'descriptive'}, 'feature_selection': 'all_columns'})
            return invoke('recommend_analysis_features', {'dataset_id': identifier, 'config': {'method': 'descriptive'}})
        if last_tool[0] == 'recommend_analysis_features':
            if receipt.get('all_selected') is not None:
                selected[:] = receipt['all_selected']
            else:
                selected.extend(receipt['selected'])
                if receipt['next_offset'] is not None:
                    return invoke('recommend_analysis_features', {'dataset_id': identifier, 'config': {'method': 'descriptive'}, 'offset': receipt['next_offset']})
            return invoke('validate_analysis', {'dataset_id': identifier, 'config': {'method': 'descriptive', 'features': selected}})
        assert receipt['valid'], receipt
        return invoke('run_analysis', {'dataset_id': identifier, 'config': {'method': 'descriptive', 'features': selected},
                                       **({'feature_selection': 'all_columns'} if selection_mode else {})})
    monkeypatch.setattr(agent, 'provider', provider)
    reply = agent.chat({**request(identifier), 'message': 'Compute descriptive statistics for every column.',
                        'apply_changes': True, 'continue_analysis': True})
    assert reply.get('continuation', {}).get('job_ids') == ['wide-analysis'], reply
    assert len(submitted) == 1 and set(submitted[0].features) == set(names)
    assert len(submitted[0].features) == 300
    assert len(calls) < agent.MAX_ROUNDS
    from app import sql_analysis
    computed = sql_analysis.run(identifier, submitted[0])
    rows = computed['tables'][0]['rows']
    assert {row['column'] for row in rows} == set(names)
    assert len(rows) == 300 and all(row['count'] == 40 for row in rows)


@pytest.mark.parametrize('name', ['validate_analysis', 'run_analysis'])
@pytest.mark.parametrize('config', [
    {'method': 'regression', 'target': 'x'}, {'method': 'descriptive', 'features': ['x']},
])
def test_all_columns_rejects_other_models_and_ambiguous_explicit_features(tmp_path, monkeypatch, configured, name, config):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'selection.sqlite3')
    identifier = storage.save('measure', pd.DataFrame({'x': list(range(40))}))['id']
    calls = []
    def provider(messages, *args):
        if not calls:
            calls.append(True)
            return {'tool_calls': [tool(name, {'dataset_id': identifier, 'config': config, 'feature_selection': 'all_columns'})]}
        receipt = json.loads(messages[-1]['content'])
        assert receipt['code'] == 'analysis_selection_invalid', receipt
        return {'content': 'Use explicit features for this request.'}
    monkeypatch.setattr(agent, 'provider', provider)
    assert not agent.chat(request(identifier))['analysis_jobs']


def test_all_numeric_screening_tool_preserves_target_and_scope(tmp_path, monkeypatch):
    from app.agent import AnalysisExecutionTool
    from app.features.agent_support.analysis_selection import resolve_features
    from app.features.analytics.agent_inputs import selection_contract

    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'screen.sqlite3')
    dataset = storage.save('signals', pd.DataFrame({'target': range(20), 'signal': range(20)}))
    args = AnalysisExecutionTool(dataset_id=dataset['id'], config={
        'method': 'mutual_information', 'target': 'target',
        'algorithm_parameters': {'neighbors': 4},
    }, feature_selection='all_columns')

    assert 'all_columns' in selection_contract('mutual_information')['features']['selection_modes']
    config = resolve_features(args).config
    assert config.target == 'target' and config.features == []
    assert config.algorithm_parameters == {'neighbors': 4, 'predictor_scope': 'all_numeric'}


def test_explicit_mutual_information_preserves_wide_user_subset(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'wide-subset.sqlite3')
    names = [f'col_{i}' for i in range(80)]
    subset = names[-1::-2]
    rows = range(30)
    identifier = storage.save('signals', pd.DataFrame({
        **{name: [i + offset for i in rows] for offset, name in enumerate(names)},
        'target': [i ** 2 for i in rows],
    }))['id']
    arguments = {'dataset_id': identifier, 'config': {
        'method': 'mutual_information', 'target': 'target', 'features': subset,
        'algorithm_parameters': {'predictor_scope': 'selected'},
    }}
    stages = iter(['validate_analysis', 'run_analysis', 'done'])
    submitted = []

    def provider(messages, *args):
        stage = next(stages)
        if stage == 'validate_analysis':
            return {'tool_calls': [tool(stage, arguments)]}
        receipt = json.loads(messages[-1]['content'])
        if stage == 'run_analysis':
            assert receipt['valid'], receipt
            return {'tool_calls': [tool(stage, arguments)]}
        assert receipt['status'] == 'queued', receipt
        return {'content': 'Submitted the requested predictors.'}

    def submit(kind, function, dataset, config, filters):
        submitted.append(config)
        return {'id': 'wide-subset', 'kind': kind, 'status': 'queued'}

    monkeypatch.setattr(agent, 'provider', provider)
    monkeypatch.setattr(agent.jobs, 'submit', submit)
    reply = agent.chat({**request(identifier), 'message': 'Screen only the specified predictors.',
                        'apply_changes': True, 'continue_analysis': True})

    assert reply.get('continuation', {}).get('job_ids') == ['wide-subset'], reply
    assert len(submitted) == 1
    assert submitted[0].features == subset
    assert submitted[0].algorithm_parameters == {'predictor_scope': 'selected'}


def test_agent_preflight_does_not_choose_unspecified_model_predictors(tmp_path, monkeypatch):
    from app.agent import AnalysisExecutionTool
    from app.features.agent_support.analysis_validation import assess

    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'no-implicit-predictors.sqlite3')
    dataset = storage.save('signals', pd.DataFrame({'x': range(20), 'target': [i ** 2 for i in range(20)]}))
    args = AnalysisExecutionTool(dataset_id=dataset['id'], config={'method': 'regression', 'target': 'target'})

    result = assess(args)
    assert not result['valid']
    assert 'Select at least 1 numeric feature.' in result['errors']
