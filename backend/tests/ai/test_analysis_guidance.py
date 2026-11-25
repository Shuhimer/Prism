"""The assistant uses the same question/design guide, without executing analyses."""
import json

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app import agent
from app.features.agent_support.app_tools import OpenApp, open_app
from app.features.agent_support.analysis_guidance import guidance
from app.features.agent_support.recovery import InputFailure
from app.features.analytics.agent_catalog import discover
from ..support.agent import dataset, configured, request, tool


def test_guide_is_discoverable_and_has_a_navigation_action(dataset):
    catalog = discover()
    assert catalog['guidance']['tool'] == 'analysis_guidance'
    assert catalog['guidance']['start'] == {'answers': {}}
    assert 'analysis_guidance' in agent.TOOLS
    proposal = open_app(OpenApp(page='statistics', analysis_category='guide', dataset_id=dataset))
    assert proposal['app_action']['analysis_category'] == 'guide'
    assert proposal['execution'] == 'apply'


@pytest.mark.parametrize(('answers', 'method'), [
    ({'goal': 'compare', 'compare_outcome': 'numeric'}, None),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'independent', 'numeric_groups': 'reference'}, 'onesample_t'),
])
def test_agent_hands_off_the_actual_path_and_optional_method_without_running(dataset, configured, monkeypatch, answers, method):
    monkeypatch.setattr(agent.jobs, 'submit', lambda *a, **k: pytest.fail('Opening the guide or setup cannot submit a job.'))

    def provider(messages, *args):
        receipt = next((json.loads(row['content']) for row in messages if row['role'] == 'tool'), None)
        if receipt is None:
            return {'tool_calls': [tool('analysis_guidance', {'answers': answers})]}
        action = {**receipt['open_app'], 'dataset_id': dataset}
        if method:
            assert method in {item['method'] for item in receipt['recommendations']}
            action['analysis_method'] = method
        return {'tool_calls': [tool('open_app', action)]}

    monkeypatch.setattr(agent, 'provider', provider)
    body = request(dataset)
    body.update(message='Open the method setup' if method else 'Open the guide where we stopped', app_changes=True)
    result = agent.chat(body)
    proposal, = result['proposals']
    assert proposal['type'] == 'app_action' and proposal['execution'] == 'apply'
    action = proposal['app_action']
    assert action['analysis_guidance'] == {'answers': answers}
    assert action['page'] == 'statistics' and action['analysis_category'] == 'guide'
    assert action['dataset_id'] == dataset and action['analysis_method'] == method
    assert result['analysis_jobs'] == []


def test_an_explicit_run_uses_the_guide_candidate_and_normal_preflight(dataset, configured, monkeypatch):
    answers = {'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'independent', 'numeric_groups': 'reference'}
    submitted = []

    def submit(kind, worker, identifier, config, filters):
        submitted.append((kind, identifier, config.method, config.features, config.null_mean, filters))
        return {'id': 'guide-analysis-job', 'kind': kind, 'status': 'queued'}

    def provider(messages, *args):
        receipts = {row['tool_call_id']: json.loads(row['content']) for row in messages if row['role'] == 'tool'}
        if 'guide' not in receipts:
            return {'tool_calls': [tool('analysis_guidance', {'answers': answers}, 'guide')]}
        method = receipts['guide']['recommendations'][0]['method']
        if 'catalog' not in receipts:
            return {'tool_calls': [tool('analysis_catalog', {'methods': [method]}, 'catalog')]}
        config = {'method': method, 'features': ['x'], 'null_mean': 2}
        params = {'dataset_id': dataset, 'config': config}
        if 'preflight' not in receipts:
            assert method in receipts['catalog']['details']
            return {'tool_calls': [tool('validate_analysis', params, 'preflight')]}
        if 'run' not in receipts:
            assert receipts['preflight']['valid']
            return {'tool_calls': [tool('run_analysis', params, 'run')]}
        return {'content': 'The requested analysis was queued.'}

    monkeypatch.setattr(agent.jobs, 'submit', submit)
    monkeypatch.setattr(agent, 'provider', provider)
    body = request(dataset)
    body.update(message='Run the recommended test for whether the average of x differs from 2.')
    result = agent.chat(body)
    assert submitted == [('analysis', dataset, 'onesample_t', ['x'], 2, [])]
    assert result['analysis_jobs'][0]['method'] == 'onesample_t'


@pytest.mark.parametrize(('answers', 'method', 'expected_issue'), [
    ({'goal': 'describe', 'numeric_design': 'independent'}, None, 'active path'),
    ({'goal': 'compare'}, 'paired_t', 'recommended method'),
    ({'goal': 'describe'}, 'paired_t', 'recommended method'),
    ({'goal': 'describe'}, 'descriptive', 'authorized dataset'),
])
def test_handoff_rejects_stale_paths_and_invalid_method_setup(answers, method, expected_issue):
    with pytest.raises(InputFailure) as failure:
        open_app(OpenApp(page='statistics', analysis_category='guide', analysis_guidance={'answers': answers}, analysis_method=method))
    assert failure.value.code == 'analysis_guidance_invalid'
    assert expected_issue in failure.value.issues[0]


def test_handoff_requires_the_guide_destination():
    with pytest.raises(InputFailure) as failure:
        open_app(OpenApp(page='data', analysis_guidance={'answers': {'goal': 'describe'}}))
    assert failure.value.code == 'analysis_guidance_invalid'


def test_handoff_can_restore_a_question_before_a_dataset_is_selected():
    answers = {'goal': 'compare'}
    action = guidance(agent.AnalysisGuidanceAnswers(answers=answers))['open_app']
    dispatched = open_app(OpenApp(**action))['app_action']
    assert dispatched['dataset_id'] is None
    assert dispatched['analysis_guidance'] == {'answers': answers}


def test_guide_setup_uses_the_same_dataset_availability_as_the_guide_screen(dataset):
    args = OpenApp(page='statistics', analysis_category='guide', dataset_id=dataset,
                   analysis_guidance={'answers': {'goal': 'association', 'association_kind': 'numeric', 'association_numeric_form': 'linear'}},
                   analysis_method='correlation')
    with pytest.raises(InputFailure) as failure:
        open_app(args)
    assert failure.value.code == 'analysis_method_unavailable'
    assert failure.value.issues
    assert open_app(args.model_copy(update={'analysis_method': None}))['app_action']['analysis_guidance'] == args.analysis_guidance.model_dump()
    with pytest.raises(HTTPException) as failure:
        open_app(args.model_copy(update={'dataset_id': 'missing'}))
    assert failure.value.status_code == 404


def test_selected_method_details_include_necessary_sample_bound_only():
    result = discover(['normality', 'welch_anova', 'descriptive'])
    assert 'sample_requirements' not in result
    assert result['details']['normality']['sample_requirement']['minimum_rows'] == 3
    assert result['details']['welch_anova']['sample_requirement']['preserves_unavailable_inference']
    assert result['details']['descriptive']['sample_requirement']['minimum_rows'] == 0
    assert all(item['sample_requirement']['scope'] == 'necessary_lower_bound' for item in result['details'].values())


def test_guidance_rejects_unknown_answers_without_exposing_them():
    with pytest.raises(InputFailure) as failure:
        guidance(agent.AnalysisGuidanceAnswers(answers={'private-node': 'private-value'}))
    assert failure.value.status_code == 422
    assert failure.value.code == 'analysis_guidance_invalid'
    assert 'private-' not in json.dumps(failure.value.issues)
    assert 'active path' in failure.value.issues[0]


@pytest.mark.parametrize('answers', [
    {'x' * 81: 'choice'}, {'goal': 'x' * 81},
    {f'node_{index}': 'choice' for index in range(13)},
])
def test_guidance_arguments_are_bounded(answers):
    with pytest.raises(ValidationError):
        agent.AnalysisGuidanceAnswers(answers=answers)


def test_screen_guidance_forbids_raw_context_fields():
    context = agent.ScreenContext(page='statistics', analysis_category='guide',
        analysis_guidance={'node_id': 'goal', 'answers': {}})
    assert context.analysis_guidance.model_dump() == {'node_id': 'goal', 'answers': {}}
    with pytest.raises(ValidationError):
        agent.ScreenContext(page='statistics', analysis_guidance={
            'node_id': 'goal', 'answers': {}, 'raw_rows': ['private row']})


@pytest.mark.parametrize(('answers', 'status'), [
    ({}, 'question'),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'unknown'}, 'clarify'),
])
def test_guidance_tool_asks_for_purpose_and_never_submits_a_job(dataset, configured, monkeypatch, answers, status):
    submitted = []
    monkeypatch.setattr(agent.jobs, 'submit', lambda *a, **k: submitted.append(a))
    receipts = []

    def provider(messages, schemas, *args):
        assert any(row['function']['name'] == 'analysis_guidance' for row in schemas)
        tools = [json.loads(row['content']) for row in messages if row['role'] == 'tool']
        if not tools:
            return {'tool_calls': [tool('analysis_guidance', {'answers': answers})]}
        receipts.extend(tools)
        return {'content': 'First choose the question you want to answer.'}

    monkeypatch.setattr(agent, 'provider', provider)
    body = request(dataset)
    body['context'].update(page='statistics', analysis_category='guide',
        analysis_guidance={'node_id': 'goal', 'answers': {}})
    result = agent.chat(body)
    assert receipts[0]['status'] == status
    if status == 'question':
        assert receipts[0]['node_id'] == 'goal'
        assert receipts[0]['question']['options']
        assert 'ask_user' in receipts[0]['next_action']
    else:
        assert [item['method'] for item in receipts[0]['recommendations']] == ['descriptive']
        assert 'Clarify the study design' in receipts[0]['next_action']
    assert result['analysis_jobs'] == [] and submitted == []


@pytest.mark.parametrize('answers', [
    {'untrusted-secret': 'private-value'},
    {'untrusted-secret' * 20: 'private-value'},
])
def test_unknown_guide_path_returns_actionable_tool_receipt(dataset, configured, monkeypatch, answers):
    receipts = []

    def provider(messages, *args):
        tools = [json.loads(row['content']) for row in messages if row['role'] == 'tool']
        if not tools:
            return {'tool_calls': [tool('analysis_guidance', {'answers': answers})]}
        receipts.extend(tools)
        return {'content': 'Choose a valid design option from the guide.'}

    monkeypatch.setattr(agent, 'provider', provider)
    result = agent.chat(request(dataset))
    receipt = receipts[0]
    assert receipt['status'] == 422 and receipt['code'] == 'analysis_guidance_invalid'
    assert 'active path' in receipt['recovery']
    assert 'private-value' not in json.dumps(receipt) and 'untrusted-secret' not in json.dumps(receipt)
    assert result['analysis_jobs'] == []


def test_handoff_validation_does_not_echo_submitted_guide_keys(dataset, configured, monkeypatch):
    answers = {'untrusted-secret' * 20: 'private-value'}
    receipts = []

    def provider(messages, *args):
        tools = [json.loads(row['content']) for row in messages if row['role'] == 'tool']
        if not tools:
            return {'tool_calls': [tool('open_app', {'page': 'statistics', 'analysis_category': 'guide',
                                                   'analysis_guidance': {'answers': answers}})]}
        receipts.extend(tools)
        return {'content': 'Provide answers from the guide.'}

    monkeypatch.setattr(agent, 'provider', provider)
    result = agent.chat({**request(dataset), 'app_changes': True})
    assert result['proposals'] == []
    assert receipts[0]['fields'][0]['path'] == 'analysis_guidance'
    assert 'untrusted-secret' not in json.dumps(receipts[0]) and 'private-value' not in json.dumps(receipts[0])
