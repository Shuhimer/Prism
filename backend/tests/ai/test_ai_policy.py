"""Workspace policy applies at the outbound boundary, including cached configs."""
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import accounts,ai_models as ai,ai_policy as policy,storage
from app.cluster.context import scope


@pytest.fixture(autouse=True)
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(ai,'validate_url',lambda url:('models.example',443,['8.8.8.8']))
    monkeypatch.setattr(ai,'probe',lambda config:{'vision_status':'unknown'})
    with storage.use_catalog(tmp_path/'policy.sqlite'):
        accounts.ensure_member()
        yield


def save_policy(**kwargs):
    return policy.put_policy(policy.Policy(**{**policy.read().model_dump(),**kwargs}))


def make(**kwargs):
    return ai.create_model(ai.ModelSettings(name='test',model='test',base_url='https://models.example/v1',**kwargs))


def test_compatible_default_and_revision_conflict():
    assert policy.get_policy()=={'allow_personal_models':True,'restrict_destinations':False,'approved_origins':[],'revision':0,'can_manage':True,'run_retention_days':30,'run_max_calls':None,'run_max_tokens':None}
    saved=save_policy(restrict_destinations=True,approved_origins=['https://MODELS.example:443/','http://internal:8000'])
    assert saved['approved_origins']==['https://models.example','http://internal:8000']
    assert saved['revision']==1
    with pytest.raises(HTTPException) as error:policy.put_policy(policy.Policy())
    assert error.value.status_code==409
    policy.enforce({'scope':'workspace','base_url':'https://models.example/v1'})
    with pytest.raises(HTTPException):policy.enforce({'base_url':'https://models.example:8443/v1'})


@pytest.mark.parametrize('destination',['https://example.com/v1','https://*.example.com','https://user:secret@example.com','file:///tmp/model','https://example.com?a=b'])
def test_policy_only_accepts_exact_origins(destination):
    with pytest.raises(ValidationError):policy.Policy(approved_origins=[destination])


def test_policy_is_workspace_scoped_and_admin_only():
    save_policy(allow_personal_models=False)
    with scope('member','local'):
        accounts.ensure_member()
        assert policy.read().allow_personal_models is False
        assert policy.get_policy()['can_manage'] is False
        with pytest.raises(HTTPException) as error:save_policy(restrict_destinations=True)
        assert error.value.status_code==403
    with scope('local','other'):
        accounts.ensure_member()
        assert policy.read().allow_personal_models is True


def test_policy_change_blocks_already_resolved_config_before_network(monkeypatch):
    model=make()
    config=ai.resolve_model(model['id'])
    save_policy(restrict_destinations=True,approved_origins=[])
    monkeypatch.setattr(ai.requests,'Session',lambda:pytest.fail('No HTTP request is allowed'))
    with pytest.raises(HTTPException) as error:ai.provider_post(config,{'messages':[]})
    assert error.value.status_code==403
    assert error.value.headers['X-Prism-Error-Code']=='ai_destination_blocked'
    assert len(ai.list_models()['models'])==1


def test_personal_policy_blocks_registration_discovery_and_selection():
    model=make()
    shared=make(scope='workspace')
    save_policy(allow_personal_models=False)
    with pytest.raises(HTTPException):make()
    with pytest.raises(HTTPException):ai.discover_models(ai.DiscoverModels(base_url='https://models.example/v1'))
    with pytest.raises(HTTPException):ai.resolve_model(model['id'])
    assert ai.resolve_model()['id']==shared['id']


def test_deleted_or_changed_model_cannot_execute_cached_config(monkeypatch):
    model=make()
    config=ai.resolve_model(model['id'])
    monkeypatch.setattr(ai.requests,'Session',lambda:pytest.fail('No stale HTTP request is allowed'))
    ai.update_model(model['id'],ai.ModelSettings(name='test',model='changed',base_url='https://models.example/v1'))
    with pytest.raises(HTTPException) as error:ai.provider_post(config,{'messages':[]})
    assert error.value.status_code==409
    ai.delete_model(model['id'])
    with pytest.raises(HTTPException) as error:ai.provider_post(config,{'messages':[]})
    assert error.value.status_code==404


def test_policy_http_contract_uses_static_route_before_model_identifier():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app=FastAPI();app.include_router(ai.router)
    with TestClient(app) as client:
        current=client.get('/api/ai-models/policy')
        assert current.status_code==200
        body={key:value for key,value in current.json().items() if key!='can_manage'}
        body.update(restrict_destinations=True,approved_origins=['http://internal:8000'])
        updated=client.put('/api/ai-models/policy',json=body)
        assert updated.status_code==200 and updated.json()['revision']==1
        assert client.put('/api/ai-models/policy',json=body).status_code==409
        blocked=client.post('/api/ai-models/discover',json={'base_url':'https://elsewhere.example/v1'})
        assert blocked.status_code==403
        assert blocked.headers['X-Prism-Error-Code']=='ai_destination_blocked'


def test_run_limits_are_persisted_and_bounded():
    save_policy(run_retention_days=7,run_max_calls=20,run_max_tokens=2000000)
    loaded=policy.read()
    assert (loaded.run_retention_days,loaded.run_max_calls,loaded.run_max_tokens)==(7,20,2000000)
    with pytest.raises(ValidationError):policy.Policy(run_retention_days=0)
    with pytest.raises(ValidationError):policy.Policy(run_max_calls=1001)
    with pytest.raises(ValidationError):policy.Policy(run_max_tokens=9999)


def test_environment_provider_obeys_destination_policy_without_network(monkeypatch):
    from app import agent
    save_policy(restrict_destinations=True,approved_origins=[])
    monkeypatch.setattr(agent.requests,'post',lambda *a,**kw:pytest.fail('Blocked environment provider must not receive data'))
    token=agent._ACTIVE_MODEL.set({'model':'env','base_url':'http://internal:8000/v1','api_key':'secret','timeout_seconds':60})
    try:
        with pytest.raises(HTTPException) as error:agent.provider([{'role':'user','content':'Confidential task'}],[],0)
        assert error.value.status_code==403
        assert error.value.headers['X-Prism-Error-Code']=='ai_destination_blocked'
    finally:agent._ACTIVE_MODEL.reset(token)


def test_stream_compatibility_retry_is_a_second_budgeted_call(monkeypatch):
    from app import agent,agent_runs,ai_usage
    model=make(scope='workspace');config=ai.resolve_model(model['id'])
    reservations=[];admissions=[];payloads=[];reconciled=[]
    monkeypatch.setattr(agent_runs,'reserve',lambda value:reservations.append(value))
    monkeypatch.setattr(agent_runs,'reconcile_usage',lambda value,usage:reconciled.append((value,usage)))
    def admit():
        admissions.append(True)
        return {'call':len(admissions)}
    monkeypatch.setattr(ai_usage,'reserve',admit)
    def post(config,payload,**kwargs):
        payloads.append(payload)
        if payload['stream']:raise ai.ProviderFailure(400,b'stream is not supported')
        return {'choices':[{'message':{'content':'done'}}],'usage':{'total_tokens':True,'prompt_tokens':10,'completion_tokens':False}}
    monkeypatch.setattr(ai,'provider_post',post)
    token=agent._ACTIVE_MODEL.set(config)
    try:result=agent.provider([{'role':'user','content':'hello'}],[],0)
    finally:agent._ACTIVE_MODEL.reset(token)
    assert len(reservations)==len(admissions)==len(payloads)==2
    assert reservations[0]==reservations[1]
    assert result['_usage']=={'prompt_tokens':10}
    assert result['_admission']['call']==2
    assert reconciled[0][1]=={'prompt_tokens':10}


def test_legacy_budget_defaults_and_explicit_new_limits():
    # Simulate the JSON persisted by the old policy editor.
    import json
    save_policy(run_max_calls=128, run_max_tokens=8000000)
    assert policy.read().run_max_calls == 128
    with policy.accounts.connection(write=True) as conn:
        policy.accounts.execute(conn, 'UPDATE prism_ai_policy SET settings=? WHERE workspace=?',
            (json.dumps({'run_max_calls':128, 'run_max_tokens':200000}), policy.identity().workspace))
    assert policy.read().run_max_calls is None
    assert policy.read().run_max_tokens == 200000
    save_policy(run_max_calls=None, run_max_tokens=None)
    assert policy.read().run_max_tokens is None
