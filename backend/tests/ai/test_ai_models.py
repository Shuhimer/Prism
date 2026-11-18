import json
import time
from unittest.mock import Mock

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from app import ai_models as ai
from app import storage
from app.cluster.context import scope


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY', Fernet.generate_key().decode())
    monkeypatch.setattr(ai, 'validate_url', lambda url: ('models.example', 443, ['8.8.8.8']))
    monkeypatch.setattr(ai, 'probe', lambda config: {'vision_status':'unknown', 'vision_evidence':'unverified', 'vision_checked_at':'now'})
    with storage.use_catalog(tmp_path / 'test.sqlite'):
        yield


def make(**kwargs):
    return ai.create_model(ai.ModelSettings(name='Provider', model='sample', base_url='https://models.example/v1', api_key='super-secret-provider-key', **kwargs))


def test_ciphertext_redaction_and_decrypt():
    result = make()
    assert result['has_api_key']
    assert 'super-secret' not in json.dumps(ai.list_models())
    with storage.connect() as conn:
        row = conn.execute('SELECT credential,settings FROM prism_ai_models').fetchone()
    assert 'super-secret' not in ''.join(row)
    assert ai.resolve_model()['api_key'] == 'super-secret-provider-key'
    updated = ai.update_model(result['id'], ai.ModelSettings(name='Renamed', model='sample', base_url='https://models.example/v1'))
    assert updated['has_api_key']
    assert ai.resolve_model()['api_key'] == 'super-secret-provider-key'


def test_subject_and_workspace_isolation():
    with scope('alice', 'workspace-a'):
        personal = make()
        shared = make(scope='workspace')
    with scope('bob', 'workspace-a'):
        assert [item['id'] for item in ai.list_models()['models']] == [shared['id']]
        with pytest.raises(HTTPException) as error:
            ai.resolve_model(personal['id'])
        assert error.value.status_code == 404
    with scope('alice', 'workspace-b'):
        assert ai.list_models()['models'] == []


def test_admin_is_server_setting(monkeypatch):
    monkeypatch.setattr(ai, 'enabled', lambda: True)
    monkeypatch.setenv('PRISM_AI_ADMIN_SUBJECTS', '["admin"]')
    with scope('user', 'w'):
        assert not ai.is_admin()
        with pytest.raises(HTTPException) as error:
            ai.create_model(ai.ModelSettings(name='x', model='x', base_url='https://models.example', scope='workspace'))
        assert error.value.status_code == 403
    with scope('admin', 'w'):
        assert ai.is_admin()


def test_missing_encryption_key_does_not_store(monkeypatch):
    monkeypatch.delenv('PRISM_AI_ENCRYPTION_KEY')
    with pytest.raises(HTTPException) as error:
        make()
    assert error.value.status_code == 503
    assert ai.list_models()['models'] == []


def test_routing_and_vision(monkeypatch):
    text = make(tags=['analysis'], priority=50)
    monkeypatch.setattr(ai, 'probe', lambda config: {'vision_status':'supported', 'vision_evidence':'verified', 'vision_checked_at':'now'})
    vision = make(tags=['general'], priority=10)
    assert ai.resolve_model(task='analysis')['id'] == text['id']
    assert ai.resolve_model(has_images=True)['id'] == vision['id']
    assert ai.resolve_model(vision['id'])['id'] == vision['id']
    with pytest.raises(HTTPException):
        ai.resolve_model(text['id'], has_images=True)
    ai.update_model(vision['id'], ai.ModelSettings(name='text mode', model='sample', base_url='https://models.example/v1', text_only=True))
    with pytest.raises(HTTPException):
        ai.resolve_model(has_images=True)


def test_insights_exclude_personal():
    make()
    assert ai.resolve_model(task='insight') is not None
    with pytest.raises(HTTPException) as error:
        ai.resolve_model(task='insight', allow_personal=False)
    assert error.value.status_code == 422
    shared = make(scope='workspace')
    assert ai.resolve_model(task='insight', allow_personal=False)['id'] == shared['id']


def test_probe_supported_unknown_and_explicit_rejection(monkeypatch):
    original = __import__('importlib').reload(ai).probe
    monkeypatch.setattr(ai, '_vision_challenge', lambda: ('test-image', {'left':'red','right':'blue'}))
    monkeypatch.setattr(ai, 'provider_post', lambda *a, **kw: {'choices':[{'message':{'content':'{"left":"red","right":"blue"}'}}]})
    config = {'model':'x', 'timeout_seconds':60}
    assert original(config)['vision_status'] == 'supported'
    def timeout(*a, **kw):
        raise TimeoutError('super-secret')
    monkeypatch.setattr(ai, 'provider_post', timeout)
    result = original(config)
    assert result['vision_status'] == 'unknown'
    assert 'super-secret' not in json.dumps(result)
    def unsupported(*a, **kw):
        raise ai.ProviderFailure(400, b'model does not support image input')
    monkeypatch.setattr(ai, 'provider_post', unsupported)
    assert original(config)['vision_status'] == 'unsupported'


@pytest.mark.parametrize('url,address', [('ftp://example.com','8.8.8.8'),('https://user:key@example.com','8.8.8.8'),('https://example.com','127.0.0.1'),('https://example.com','169.254.169.254'),('https://example.com','10.0.0.1'),('https://example.com','::1')])
def test_ssrf(monkeypatch, url, address):
    from importlib import reload
    reload(ai)
    monkeypatch.setattr(ai.socket, 'getaddrinfo', lambda *a, **kw: [(2,1,6,'',(address,443))])
    monkeypatch.delenv('PRISM_AI_ALLOWED_HOSTS', raising=False)
    with pytest.raises(HTTPException):
        ai.validate_url(url)


def test_private_host_requires_server_allowlist(monkeypatch):
    from importlib import reload
    reload(ai)
    monkeypatch.setattr(ai.socket, 'getaddrinfo', lambda *a, **kw: [(2,1,6,'',('10.0.0.1',443))])
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS', '["models.internal"]')
    assert ai.validate_url('https://models.internal/v1')[2] == ['10.0.0.1']


def test_expired_call_does_not_connect(monkeypatch):
    with pytest.raises(TimeoutError):
        ai.provider_post({'base_url':'https://models.example', 'timeout_seconds':60}, {}, deadline=time.monotonic()-1)


def test_model_specific_token_parameter(monkeypatch):
    captured = []
    def provider(config, payload, **kwargs):
        captured.append(payload)
        return {'choices': [{'message': {'content': '{"left":"red","right":"blue"}'}}]}
    from importlib import reload
    actual_probe = reload(ai).probe
    monkeypatch.setattr(ai, '_vision_challenge', lambda: ('test-image', {'left':'red','right':'blue'}))
    monkeypatch.setattr(ai, 'provider_post', provider)
    assert actual_probe({'model': 'x', 'timeout_seconds': 60, 'token_parameter': 'max_completion_tokens'})['vision_status'] == 'supported'
    assert 'max_completion_tokens' not in captured[0]
    assert 'max_tokens' not in captured[0]


def test_http_and_https_default_ports(monkeypatch):
    from importlib import reload
    reload(ai)
    monkeypatch.setattr(ai.socket,'getaddrinfo',lambda *a,**kw:[(2,1,6,'',('8.8.8.8',80))])
    assert ai.validate_url('http://models.example/v1')[1]==80
    assert ai.validate_url('https://models.example/v1')[1]==443


def test_discovery_redacts_failures_and_accepts_optional_token(monkeypatch):
    observed=[]
    def response(config,payload,**kwargs):
        observed.append((config,kwargs))
        return {'data':[{'id':'text-model'},{'id':'vision-model'},{'id':'text-model'}]}
    monkeypatch.setattr(ai,'provider_post',response)
    assert ai.discover_models(ai.DiscoverModels(base_url='http://models.example/v1'))['models']==['text-model','vision-model']
    assert observed[0][0]['api_key'] is None and observed[0][1]['models']
    def error(*args,**kwargs):raise ValueError('secret-key-should-not-escape')
    monkeypatch.setattr(ai,'provider_post',error)
    with pytest.raises(HTTPException) as caught:ai.discover_models(ai.DiscoverModels(base_url='http://models.example/v1',api_key='secret-key-should-not-escape'))
    assert 'secret-key' not in str(caught.value)

@pytest.mark.parametrize('url,code', [
    ('ftp://models.internal/v1','ai_url_invalid'),
    ('http://user:secret@models.internal/v1','ai_url_invalid'),
    ('http://models.internal:0/v1','ai_url_invalid'),
    ('http://models.internal:8000/v1','ai_host_blocked'),
])
def test_destination_diagnostics_without_secrets(monkeypatch,url,code):
    from importlib import reload
    reload(ai)
    monkeypatch.delenv('PRISM_AI_ALLOWED_HOSTS',raising=False)
    monkeypatch.setattr(ai.socket,'getaddrinfo',lambda *a,**kw:[(2,1,6,'',('192.168.1.20',8000))])
    with pytest.raises(HTTPException) as caught:ai.validate_url(url)
    assert caught.value.headers['X-Prism-Error-Code']==code
    assert 'secret' not in caught.value.detail


def test_internal_discovery_requires_exact_host_and_accepts_http(monkeypatch):
    from importlib import reload
    reload(ai)
    monkeypatch.setattr(ai.socket,'getaddrinfo',lambda *a,**kw:[(2,1,6,'',('192.168.1.20',8000))])
    monkeypatch.setattr(ai,'provider_post',lambda *a,**kw:{'data':[{'id':'internal-text'}]})
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS','["http://models.internal:8000/v1"]')
    with pytest.raises(HTTPException) as caught:ai.discover_models(ai.DiscoverModels(base_url='http://models.internal:8000/v1'))
    assert caught.value.headers['X-Prism-Error-Code']=='ai_host_blocked'
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS','[" models.internal "]')
    assert ai.discover_models(ai.DiscoverModels(base_url='http://models.internal:8000/v1'))['models']==['internal-text']


def test_dns_failure_has_actionable_diagnostic(monkeypatch):
    from importlib import reload
    reload(ai)
    def fail(*a,**kw):raise ai.socket.gaierror('private resolver details')
    monkeypatch.setattr(ai.socket,'getaddrinfo',fail)
    with pytest.raises(HTTPException) as caught:ai.validate_url('http://model.internal/v1')
    assert caught.value.headers['X-Prism-Error-Code']=='ai_dns_failed'
    assert 'private resolver' not in caught.value.detail


@pytest.mark.parametrize('status,code',[(401,'ai_auth_failed'),(404,'ai_models_missing'),(500,'ai_provider_failed')])
def test_discovery_provider_status_diagnostics_redact_body(monkeypatch,status,code):
    def fail(*a,**kw):raise ai.ProviderFailure(status,b'secret-token')
    monkeypatch.setattr(ai,'provider_post',fail)
    with pytest.raises(HTTPException) as caught:ai.discover_models(ai.DiscoverModels(base_url='http://model.internal/v1'))
    assert caught.value.headers['X-Prism-Error-Code']==code
    assert 'secret-token' not in caught.value.detail

@pytest.mark.parametrize('value',[
    'aaa.com', ' AAA.com ', 'aaa.com,bbb.com', '["aaa.com"]',
    '"aaa.com"', '"aaa.com,bbb.com"', "'[\"aaa.com\"]'", "'aaa.com'",
    json.dumps('["aaa.com"]'),
])
def test_allowlist_deployment_string_formats(monkeypatch,value):
    from importlib import reload
    reload(ai)
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS',value)
    monkeypatch.setattr(ai.socket,'getaddrinfo',lambda *a,**kw:[(2,1,6,'',('10.0.0.20',8000))])
    assert ai.validate_url('http://aaa.com:8000/v1')[0]=='aaa.com'
    with pytest.raises(HTTPException) as caught:ai.validate_url('http://not-aaa.com:8000/v1')
    assert caught.value.headers['X-Prism-Error-Code']=='ai_host_blocked'


def test_discovery_success_does_not_imply_credential_storage_ready(monkeypatch):
    monkeypatch.delenv('PRISM_AI_ENCRYPTION_KEY')
    monkeypatch.setattr(ai,'provider_post',lambda *a,**kw:{'data':[{'id':'internal-text'}]})
    assert ai.discover_models(ai.DiscoverModels(base_url='http://models.example/v1',api_key='synthetic-token'))['models']==['internal-text']
    assert ai.list_models()['credential_storage_ready'] is False
    with pytest.raises(HTTPException) as caught:make()
    assert caught.value.headers['X-Prism-Error-Code']=='ai_encryption_unavailable'
    assert not ai.list_models()['models']
    # Tokenless providers do not require credential encryption.
    assert ai.create_model(ai.ModelSettings(name='No token',model='internal-text',base_url='http://models.example/v1'))['has_api_key'] is False
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY',Fernet.generate_key().decode())
    assert ai.list_models()['credential_storage_ready'] is True
    registered=make()
    assert registered['has_api_key'] is True
    assert ai.resolve_model(model_id=registered['id'])['api_key']=='super-secret-provider-key'


def test_invalid_encryption_key_and_changed_key_are_distinct(monkeypatch):
    registered=make()
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY','not-a-fernet-key')
    assert ai.list_models()['credential_storage_ready'] is False
    with pytest.raises(HTTPException) as caught:make()
    assert caught.value.headers['X-Prism-Error-Code']=='ai_encryption_unavailable'
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY',Fernet.generate_key().decode())
    with pytest.raises(HTTPException) as caught:ai.resolve_model(model_id=registered['id'])
    assert caught.value.headers['X-Prism-Error-Code']=='ai_encryption_mismatch'


def test_legacy_output_settings_are_ignored():
    result=make(max_output_tokens=16384,token_parameter='max_tokens')
    assert 'max_output_tokens' not in result
    assert 'token_parameter' not in ai.resolve_model()
    assert result['context_window']==1048576



@pytest.mark.parametrize('effort',[None,'none','minimal','low','medium','high','xhigh'])
@pytest.mark.parametrize('model_scope',['personal','workspace'])
def test_reasoning_effort_saved_resolved_and_sent(monkeypatch,effort,model_scope):
    from app import agent
    saved=make(reasoning_effort=effort,scope=model_scope)
    assert saved['reasoning_effort']==effort
    assert ai.list_models()['models'][0]['reasoning_effort']==effort
    config=ai.resolve_model(saved['id'])
    captured=[]
    def provider(config,payload,**kwargs):
        captured.append(payload)
        return {'choices':[{'message':{'content':'ok'}}]}
    monkeypatch.setattr(ai,'provider_post',provider)
    token=agent._ACTIVE_MODEL.set(config)
    try: assert agent.provider([],[],time.monotonic()+60)['content']=='ok'
    finally: agent._ACTIVE_MODEL.reset(token)
    if effort is None: assert 'reasoning_effort' not in captured[0]
    else: assert captured[0]['reasoning_effort']==effort
    updated=ai.update_model(saved['id'],ai.ModelSettings(name='Edited',model='sample',base_url='https://models.example/v1',scope=model_scope,reasoning_effort=None))
    assert updated['reasoning_effort'] is None
    assert updated['has_api_key']


def test_reasoning_effort_rejects_unknown_and_legacy_omits_parameter(monkeypatch):
    with pytest.raises(ValueError): ai.ModelSettings(name='x',model='x',base_url='https://models.example',reasoning_effort='ultra')
    saved=make()
    with storage.connect() as conn:
        row=conn.execute('SELECT settings FROM prism_ai_models WHERE id=?',(saved['id'],)).fetchone()
        settings=json.loads(row[0]);settings.pop('reasoning_effort')
        conn.execute('UPDATE prism_ai_models SET settings=? WHERE id=?',(json.dumps(settings),saved['id']))
    from app import agent
    def provider(config,payload,**kwargs):
        assert 'reasoning_effort' not in payload
        return {'choices':[{'message':{'content':'ok'}}]}
    monkeypatch.setattr(ai,'provider_post',provider)
    token=agent._ACTIVE_MODEL.set(ai.resolve_model(saved['id']))
    try: agent.provider([],[],time.monotonic()+60)
    finally: agent._ACTIVE_MODEL.reset(token)


def test_explicit_model_is_not_replaced_by_environment_or_priority(monkeypatch):
    from app import agent
    monkeypatch.setenv('PRISM_AI_MODEL', 'gpt-4o')
    selected = ai.create_model(ai.ModelSettings(name='GLM', model='glm-5.3', base_url='https://models.example/v1'))
    make(priority=100, tags=['analysis'])
    config = agent.require_enabled(model_id=selected['id'], message='analyze data')
    assert config['model'] == 'glm-5.3'
    captured = []
    def post(config, payload, **kwargs):
        captured.append(payload)
        return {'model':'gateway-alias','choices':[{'message':{'content':'ok'}}]}
    monkeypatch.setattr(ai, 'provider_post', post)
    token = agent._ACTIVE_MODEL.set(config)
    try:
        result = agent.provider([{'role':'user','content':'hello'}], [], time.monotonic()+60)
    finally:
        agent._ACTIVE_MODEL.reset(token)
    assert captured[0]['model'] == 'glm-5.3'
    assert result['_provider_model'] == 'gateway-alias'
    with pytest.raises(HTTPException) as error:
        agent.require_enabled(model_id='deleted-model')
    assert error.value.status_code == 404


def test_queued_chat_and_prompts_pin_selected_model(monkeypatch):
    from app import agent
    selected = make()
    monkeypatch.setattr(agent, 'enqueue', lambda kind, payload: payload)
    context = agent.ScreenContext(page='builder')
    chat = agent.post_chat(agent.ChatRequest(message='Create a chart',context=context))
    prompts = agent.post_prompts(agent.PromptRequest(context=context))
    assert chat['spec']['model_id'] == selected['id']
    assert prompts['spec']['model_id'] == selected['id']


def test_context_window_is_saved_and_legacy_defaults_are_public():
    saved=make(context_window=64000,max_output_tokens=4096)
    assert saved['context_window']==64000
    assert ai.resolve_model(saved['id'])['context_window']==64000
    with storage.connect() as conn:
        row=conn.execute('SELECT settings FROM prism_ai_models WHERE id=?',(saved['id'],)).fetchone()
        data=json.loads(row[0]);data.pop('context_window')
        conn.execute('UPDATE prism_ai_models SET settings=? WHERE id=?',(json.dumps(data),saved['id']))
    assert ai.resolve_model(saved['id'])['context_window']==1048576


def test_vision_challenge_is_valid_image_and_matches_regions():
    import base64
    from io import BytesIO
    from PIL import Image
    colors={'red':(255,0,0),'blue':(0,0,255),'green':(0,180,0),'yellow':(255,255,0),'black':(0,0,0),'white':(255,255,255)}
    encoded, expected=ai._vision_challenge()
    image=Image.open(BytesIO(base64.b64decode(encoded)))
    assert image.size==(128,64)
    assert expected['left']!=expected['right']
    assert image.getpixel((32,32))==colors[expected['left']]
    assert image.getpixel((96,32))==colors[expected['right']]


def test_vision_probe_accepts_text_blocks_and_rejects_wrong_colors(monkeypatch):
    from importlib import reload
    reload(ai)
    monkeypatch.setattr(ai,'_vision_challenge',lambda:('test-image',{'left':'yellow','right':'blue'}))
    captured=[]
    def provider(config,payload,**kwargs):
        captured.append(payload)
        return {'choices':[{'message':{'content':[{'type':'text','text':'```json\n{"left":"Yellow","right":"Blue"}\n```'}]}}]}
    monkeypatch.setattr(ai,'provider_post',provider)
    assert ai.probe({'model':'vision-test','timeout_seconds':60})['vision_status']=='supported'
    assert captured[0]['messages'][0]['content'][1]['image_url']['url'].startswith('data:image/png;base64,')
    assert 'yellow' not in captured[0]['messages'][0]['content'][0]['text'].split('Use English')[0]
    monkeypatch.setattr(ai,'provider_post',lambda *a,**kw:{'choices':[{'message':{'content':'{"left":"red","right":"blue"}'}}]})
    assert ai.probe({'model':'vision-test','timeout_seconds':60})['vision_status']=='unknown'
    monkeypatch.setattr(ai,'provider_post',lambda *a,**kw:{'choices':[{'finish_reason':'length','message':{'content':''}}]})
    assert 'output budget' in ai.probe({'model':'vision-test','timeout_seconds':60})['vision_evidence']


def test_saved_discovery_credential_is_pinned_to_same_api_root(monkeypatch):
    model=make();seen=[]
    monkeypatch.setattr(ai,'provider_post',lambda config,*args,**kwargs:seen.append(config.copy()) or {'data':[{'id':'sample'}]})
    assert ai.discover_models(ai.DiscoverModels(base_url='https://models.example/v1/',model_id=model['id']))['models']==['sample']
    assert seen[-1]['api_key']=='super-secret-provider-key'
    ai.discover_models(ai.DiscoverModels(base_url='https://different.example/v1',model_id=model['id']))
    assert seen[-1]['api_key'] is None
    ai.discover_models(ai.DiscoverModels(base_url='https://models.example/different-path',model_id=model['id']))
    assert seen[-1]['api_key'] is None
    ai.discover_models(ai.DiscoverModels(base_url='https://models.example/v1',model_id=model['id'],api_key='new-user-token'))
    assert seen[-1]['api_key']=='new-user-token'
    assert all('model_id' not in value for value in seen)


def test_saved_discovery_credential_obeys_subject_and_workspace_boundaries(monkeypatch):
    with scope('alice','one'):model=make()
    monkeypatch.setattr(ai,'provider_post',lambda *_args,**_kwargs:pytest.fail('unauthorized discovery must not contact a provider'))
    for subject,workspace in [('bob','one'),('alice','two')]:
        with scope(subject,workspace),pytest.raises(HTTPException) as denied:
            ai.discover_models(ai.DiscoverModels(base_url='https://models.example/v1',model_id=model['id']))
        assert denied.value.status_code==404


def test_saved_workspace_model_discovery_requires_management_permission(monkeypatch):
    model=make(scope='workspace');monkeypatch.setattr(ai,'is_admin',lambda:False)
    monkeypatch.setattr(ai,'provider_post',lambda *_args,**_kwargs:pytest.fail('member must not discover through a workspace credential'))
    with pytest.raises(HTTPException) as denied:
        ai.discover_models(ai.DiscoverModels(base_url='https://models.example/v1',model_id=model['id']))
    assert denied.value.status_code==403


def test_endpoint_change_cannot_forward_a_retained_secret(monkeypatch):
    model=make();seen=[]
    monkeypatch.setattr(ai,'probe',lambda config:seen.append(config.copy()) or {'vision_status':'unknown','vision_evidence':'fixture','vision_checked_at':'now'})
    with pytest.raises(HTTPException) as blocked:
        ai.update_model(model['id'],ai.ModelSettings(name='Changed',model='sample',base_url='https://different.example/v1'))
    assert blocked.value.headers['X-Prism-Error-Code']=='ai_token_reentry_required' and not seen
    assert ai.resolve_model(model['id'])['base_url']=='https://models.example/v1'
    changed=ai.update_model(model['id'],ai.ModelSettings(name='Changed',model='sample',base_url='https://different.example/v1',api_key='new-endpoint-token'))
    assert changed['has_api_key'] and seen[-1]['api_key']=='new-endpoint-token'
    anonymous=ai.update_model(model['id'],ai.ModelSettings(name='Anonymous',model='sample',base_url='https://anonymous.example/v1',api_key=''))
    assert not anonymous['has_api_key'] and seen[-1]['api_key']==''


def test_same_api_root_trailing_slash_retains_token(monkeypatch):
    model=make();seen=[]
    monkeypatch.setattr(ai,'probe',lambda config:seen.append(config.copy()) or {'vision_status':'unknown','vision_evidence':'fixture','vision_checked_at':'now'})
    changed=ai.update_model(model['id'],ai.ModelSettings(name='Slash',model='sample',base_url='https://models.example/v1/'))
    assert changed['has_api_key'] and seen[-1]['api_key']=='super-secret-provider-key'


def test_workspace_model_delegate_is_not_policy_administrator(monkeypatch):
    from app import accounts, ai_policy
    original_is_admin = ai.is_admin
    def delegated_admin(workspace_admin=None):
        with monkeypatch.context() as patch:
            patch.setattr(ai, 'enabled', lambda: True)
            return original_is_admin(workspace_admin)
    monkeypatch.setattr(ai, 'is_admin', delegated_admin)
    monkeypatch.setenv('PRISM_AI_ADMIN_SUBJECTS', '["delegate"]')
    with scope('delegate', 'workspace-a'):
        accounts.ensure_member()
        flags = ai.list_models()
        assert flags['can_manage_workspace_models'] is True
        assert flags['can_edit_workspace_policy'] is False
        assert flags['is_admin'] is True and flags['can_manage_workspace'] is True
        shared = make(scope='workspace')
        assert shared['can_edit']
        with pytest.raises(HTTPException) as denied:
            ai_policy.put_policy(ai_policy.Policy())
        assert denied.value.status_code == 403
    with scope('member', 'workspace-a'):
        accounts.ensure_member()
        flags = ai.list_models()
        assert not flags['can_manage_workspace_models'] and not flags['can_edit_workspace_policy']
        assert not flags['models'][0]['can_edit']
        with pytest.raises(HTTPException):
            ai.update_model(shared['id'], ai.ModelSettings(name='x', model='x', base_url='https://models.example'))
    with scope('local', 'workspace-b'):
        accounts.ensure_member()
        flags = ai.list_models()
        assert flags['can_manage_workspace_models'] and flags['can_edit_workspace_policy']
        assert not flags['models']


def test_registry_resolves_workspace_role_once_for_shared_models(monkeypatch):
    from app import accounts
    make(scope='workspace')
    make(scope='workspace')
    role = Mock(return_value=True)
    monkeypatch.setattr(accounts, 'is_admin', role)
    result = ai.list_models()
    assert len(result['models']) == 2
    assert all(model['can_edit'] for model in result['models'])
    assert result['can_edit_workspace_policy']
    role.assert_called_once_with()
