"""The assistant uses the same question/design guide, without executing analyses."""
import json

import pytest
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
