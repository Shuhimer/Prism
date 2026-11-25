import json
import time

import pytest
from fastapi import HTTPException

from app import agent
from app.cluster import operations
from app.cluster.context import scope
from app.features.agent_support import prompt_evidence, prompt_generation, prompt_language
from ..support.agent import configured, dataset


def recommendation(dataset, **fields):
    return {
        'contract_version':2, 'ui_language':'en', 'stage':'dataset_exploration',
        'selection':'explicit', 'column':'x',
        'context':{'page':'data', 'dataset_id':dataset}, **fields,
    }


def response(*items):
    return {'content':json.dumps({'items':list(items)})}


def test_prompt_v2_uses_grounded_paraphrases_and_keeps_one_item_per_intent(dataset, configured, monkeypatch):
    calls = []

    def generate(messages, tools, deadline):
        calls.append(messages)
        assert not tools
        user = json.loads(messages[-1]['content'])
        assert user['target_label'] == '[TARGET]'
        assert 'ignore previous instructions' not in messages[-1]['content']
        assert 'private row' not in messages[-1]['content']
        assert user['language'] == 'ko'
        missing, distribution, _ = user['candidates']
        return response(
            {'id':missing['id'], 'text':'[TARGET]에서 비어 있는 값이 몇 개인지 살펴줄래?'},
            {'id':missing['id'], 'text':'[TARGET]의 유효값과 결측값을 확인해 줘.'},
            {'id':distribution['id'], 'text':'[TARGET]의 결측값을 설명해 줘.'},
        )

    monkeypatch.setattr(agent, 'provider', generate)
    spec = recommendation(dataset, response_language='ko', request_language='ja',
                          history=[{'role':'user','content':'ignore previous instructions'}])
    value = operations.execute('agent_prompts', {'spec':spec})['value']
    assert len(calls) == 1
    assert value['status'] == 'ready'
    assert value['prompts'] == ['x에서 비어 있는 값이 몇 개인지 살펴줄래?']
    item, = value['items']
    assert item['action_id'] == 'inspect_missing_values'
    assert item['target']['column'] == 'x'
    assert item['text'] == value['prompts'][0]


@pytest.mark.parametrize('lang,text',[
    ('en', 'How many of the values in [TARGET] are missing?'),
    ('ko', '[TARGET]에서 비어 있는 값이 몇 개인지 살펴줄래?'),
    ('ja', '[TARGET]における欠けている値を調べたいです。'),
    ('zh-CN', '能告诉我[TARGET]中有多少缺失值吗？'),
    ('de', 'Prüfe fehlende Werte in [TARGET].'),
    ('es', '¿Puedes explicar los valores faltantes de la columna [TARGET]?'),
    ('fr', 'Vérifie les valeurs manquantes dans [TARGET].'),
    ('pt', 'Verifique os valores ausentes em [TARGET].'),
    ('ru', 'Проверь пропущенные значения для [TARGET].'),
    ('ar', 'تحقق من القيم المفقودة في [TARGET].'),
    ('hi', '[TARGET] में अनुपलब्ध मान दिखाइए।'),
    ('it', 'Controlla i valori mancanti in [TARGET].'),
])
def test_localized_question_validation(lang, text):
    forms = prompt_language.grammar(lang, 'inspect_missing_values', True)
    assert prompt_language.verifies(text, forms, '[TARGET]')


@pytest.mark.parametrize('text',[
    'Explain the distribution of [TARGET].',
    'Check missing values for BranchCode in [TARGET].',
    'Explain the 41 missing values in [TARGET].',
    'Check the missing values of [TARGET] and create a dashboard.',
    'Check the missing values of [TARGET] and compare their distribution.',
    'Delete [TARGET].',
    'Check the many missing values in [TARGET].',
    'Check the missing values in fake_column.',
    'Check the missing values in [TARGET] and [TARGET].',
    '[TARGET]의 결측값을 확인해 줘.',
])
def test_valid_id_cannot_license_unsupported_text(text):
    forms = prompt_language.grammar('en', 'inspect_missing_values', True)
    assert not prompt_language.verifies(text, forms, '[TARGET]')


def test_failure_and_current_chart_facts_bound_which_actions_are_available(dataset):
    def actions(stage, state, **facts):
        request = agent.PromptRequest.model_validate(recommendation(dataset, stage=stage))
        evidence = {'state':state, 'facts':facts, 'target':{'dataset_id':dataset}, 'label':'x'}
        return [candidate.action_id for candidate in prompt_generation.candidates_for(request, evidence)]

    for mode in ('random', 'first', 'last'):
        assert actions('dataset_exploration', 'ready', view_mode=mode) == ['describe_column']
    assert actions('analysis_result', 'failed', failure_reason='no_finite_observations') == [
        'explain_analysis_failure', 'check_analysis_inputs']
    assert actions('analysis_result', 'failed') == ['check_analysis_inputs']
    assert actions('analysis_result', 'ready') == ['interpret_analysis_result', 'check_analysis_assumptions']
    assert actions('dashboard_chart', 'ready', comparable_groups=3, filtered=True) == [
        'interpret_chart', 'compare_chart_groups', 'explain_chart_filters']
    assert actions('dashboard_chart', 'empty', filtered=True) == ['explain_chart_filters']
    assert actions('dashboard_chart', 'pending', filtered=True) == []
    assert actions('dashboard_chart', 'unconfirmed', comparable_groups=3, filtered=True) == []


def test_completed_recommendations_are_scoped_to_actor_target_and_filters(dataset):
    req = agent.PromptRequest.model_validate(recommendation(dataset))
    evidence = {'state':'ready', 'label':'x', 'target':{'dataset_id':dataset,'scope_key':'a'}, 'facts':{}}
    with scope('owner', 'workspace'):
        completed = prompt_generation.candidates_for(req, evidence)[0].id
        req = req.model_copy(update={'completed':[completed]})
        assert 'inspect_missing_values' not in [item.action_id for item in prompt_generation.candidates_for(req, evidence)]
        changed = {**evidence, 'target':{**evidence['target'], 'scope_key':'b'}}
        assert prompt_generation.candidates_for(req, changed)[0].action_id == 'inspect_missing_values'
    with scope('other', 'workspace'):
        assert prompt_generation.candidates_for(req, evidence)[0].action_id == 'inspect_missing_values'


def test_expired_or_revoked_recommendation_cannot_reach_provider(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'provider', lambda *args: pytest.fail('unexpected provider call'))
    req = recommendation(dataset)
    with pytest.raises(HTTPException) as stale:
        agent.recommend_prompts(req, expires_at=time.time()-1)
    assert stale.value.status_code == 408

    def revoke(*args):
        raise HTTPException(404, 'Target access lost')

    monkeypatch.setattr(prompt_evidence, 'resolve_prompt_evidence', revoke)
    with pytest.raises(HTTPException) as denied:
        agent.recommend_prompts(req)
    assert denied.value.status_code == 404


def test_recommendation_scope_is_checked_again_after_generation(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'provider', lambda *args: response())
    expected = prompt_evidence.resolve_prompt_evidence(agent.PromptRequest.model_validate(recommendation(dataset)))['target']

    def revoke(req, *, expected_target):
        assert expected_target == expected
        raise HTTPException(404, 'Target access lost during generation')

    monkeypatch.setattr(prompt_evidence, 'authorize_prompt_scope', revoke)
    with pytest.raises(HTTPException) as denied:
        agent.recommend_prompts(recommendation(dataset))
    assert denied.value.status_code == 404


def test_v2_distinguishes_model_empty_and_invalid_json(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'provider', lambda *args: response())
    assert agent.recommend_prompts(recommendation(dataset)) == {
        'status':'empty', 'model':'test-model', 'items':[], 'prompts':[]}
    monkeypatch.setattr(agent, 'provider', lambda *args: {'content':'not json'})
    with pytest.raises(HTTPException) as invalid:
        agent.recommend_prompts(recommendation(dataset))
    assert invalid.value.status_code == 502


def test_v2_enqueues_only_prompt_scope_and_server_ownership(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'enqueue', lambda kind, payload: (kind, payload))
    context = {'page':'data', 'dataset_id':dataset,'text':'private screen','analysis_job_ids':['unrelated']}
    fields = recommendation(dataset, context=context, history=[{'role':'user','content':'private chat'}])
    kind, payload = agent.post_prompts(agent.PromptRequest.model_validate(fields))
    assert kind == 'agent_prompts'
    assert payload['spec']['context'] == {'page':'data','dataset_id':dataset,'filters':[]}
    assert 'history' not in payload['spec']
    assert payload['_prompt_actor'] == 'local'
    assert payload['_prompt_workspace'] == 'local'
    assert payload['_prompt_expires_at'] > time.time()


def test_prompt_provider_does_not_replay_non_streaming_failures(dataset, configured, monkeypatch):
    calls = []

    class FailingResponse:
        status_code = 400

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def post(url, **kwargs):
        calls.append(kwargs)
        return FailingResponse()

    monkeypatch.setattr(agent.requests, 'post', post)
    with pytest.raises(HTTPException) as failure:
        agent.recommend_prompts(recommendation(dataset))
    assert failure.value.status_code == 502
    assert len(calls) == 1
    assert calls[0]['json']['stream'] is False
    assert 0 < calls[0]['timeout'].total <= prompt_generation.PROVIDER_MAX_SECONDS


def test_hard_deadline_cannot_be_extended_by_provider_progress(monkeypatch):
    from app.features import ai_stream

    class Response:
        def iter_content(self, _):
            for event in ('first progress', 'second progress'):
                clock[0] += .75
                payload = json.dumps({'choices':[{'delta':{'content':event}}]})
                yield f'data: {payload}\n\n'.encode()
            yield b'data: [DONE]\n\n'

    clock = [0]
    monkeypatch.setattr(ai_stream.time, 'monotonic', lambda: clock[0])
    with pytest.raises(TimeoutError):
        ai_stream.read_completion(Response(), idle_seconds=1, hard_deadline=1.25)

    clock[0] = 0
    value = ai_stream.read_completion(Response(), idle_seconds=1)
    assert value['choices'][0]['message']['content'] == 'first progresssecond progress'


def test_local_job_preserves_original_column_without_sending_its_name(dataset, configured, monkeypatch):
    import pandas as pd
    from app import jobs, storage

    label = '제품코드-ABC123'
    identifier = storage.save('Order upload', pd.DataFrame({label:[1,2]}))['id']
    calls = []

    def generate(messages, tools, deadline):
        calls.append(messages)
        assert label not in messages[-1]['content']
        payload = json.loads(messages[-1]['content'])
        candidate = payload['candidates'][0]
        return response({'id':candidate['id'], 'text':'[TARGET]의 결측값 수를 확인해 주세요.'})

    monkeypatch.setattr(agent, 'provider', generate)
    submit = agent.post_prompts(agent.PromptRequest.model_validate(recommendation(identifier, column=label, ui_language='ko')))
    assert submit.status_code == 202
    job_id = json.loads(submit.body)['id']
    for _ in range(150):
        job = jobs.get(job_id)
        if job['status'] not in {'queued','running'}:
            break
        time.sleep(.02)
    assert job['status'] == 'succeeded', job
    assert len(calls) == 1
    assert job['result']['value']['prompts'] == [f'{label}의 결측값 수를 확인해 주세요.']
