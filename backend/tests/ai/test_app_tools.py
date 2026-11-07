import json
import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import accounts,agent,storage
from app.features.agent_support.app_tools import CapabilityRequest,OperationRequest,OpenApp,WorkspaceMetadata,capabilities,execute,registry,workspace_metadata,open_app
from ..support.agent import dataset,configured,request,tool


def test_workspace_metadata_discovers_other_sources_and_all_pages(dataset):
    other=storage.save('other source',pd.DataFrame({'amount':[4.,8.]}))['id']
    first=workspace_metadata(WorkspaceMetadata(limit=1))
    second=workspace_metadata(WorkspaceMetadata(offset=first['next_offset'],limit=1))
    assert {r['dataset_id'] for page in [first,second] for r in page['datasets']}=={dataset,other}
    assert second['next_offset'] is None
    assert 'private row' not in json.dumps([first,second])
    assert all('non_null_count' in c for page in [first,second] for row in page['datasets'] for c in row['columns'])


def test_profile_write_reuses_revisions_and_audit(dataset):
    profile=accounts.me()
    body={k:profile[k] for k in ['display_name','preferences','revision']}
    body['preferences']={**body['preferences'],'theme':'dark','show_library':False}
    args=OperationRequest(operation='profile.update',arguments=body)
    result=execute(args,apply_changes=True)
    assert result['changed'] and result['result']['preferences']['theme']=='dark'
    assert not accounts.me()['preferences']['show_library']
    with pytest.raises(HTTPException) as conflict:execute(args,apply_changes=True)
    assert conflict.value.status_code==409
    assert accounts.me()['revision']==profile['revision']+1
    with accounts.connection() as conn:
        assert accounts.execute(conn,"SELECT count(*) AS n FROM prism_account_audit WHERE action='profile.update'").fetchone()['n']==1


def test_writes_admin_and_unknown_operations_cannot_bypass_policy(dataset,monkeypatch):
    before=accounts.me()
    with pytest.raises(HTTPException) as disabled:
        execute(OperationRequest(operation='profile.update',arguments={k:before[k] for k in ['display_name','preferences','revision']}),apply_changes=False)
    assert disabled.value.status_code==403
    monkeypatch.setattr(accounts,'is_admin',lambda:False)
    names={item['operation'] for item in capabilities(CapabilityRequest())['operations']}
    assert 'accounts.update' not in names and 'profile.update' in names and 'connections.available' in names
    assert not execute(OperationRequest(operation='connections.available'),apply_changes=False)['changed']
    with pytest.raises(HTTPException) as denied:execute(OperationRequest(operation='accounts.read'),apply_changes=True)
    assert denied.value.status_code==403
    with pytest.raises(ValueError):execute(OperationRequest(operation='arbitrary.http',arguments={'url':'http://example.invalid'}),apply_changes=True)
    with pytest.raises(ValueError):execute(OperationRequest(operation='ai.models.create',arguments={'api_key':'do-not-send'}),apply_changes=True)
    assert accounts.me()['revision']==before['revision']


def test_capabilities_have_real_schemas_and_navigation_is_validated(dataset,monkeypatch):
    values=registry()
    assert len(values)>=35
    for name in values:
        assert capabilities(CapabilityRequest(operation=name))['input_schema']['type']=='object'
    storage.authorize_payload(open_app(OpenApp(settings='profile')))
    assert open_app(OpenApp(page='data',dataset_id=dataset))['app_action']['dataset_id']==dataset
    with pytest.raises(ValidationError):OpenApp(settings='shell',page='execute')
    with pytest.raises(HTTPException):open_app(OpenApp(dataset_id='missing'))
    monkeypatch.setattr(accounts,'is_admin',lambda:False)
    with pytest.raises(HTTPException):open_app(OpenApp(settings='accounts'))


def test_agent_setting_changes_are_terminal_receipts(dataset,configured,monkeypatch):
    profile=accounts.me();body={k:profile[k] for k in ['display_name','preferences','revision']};body['preferences']['theme']='dark'
    called=[]
    def provider(messages,tools,*rest):
        called.append(True)
        return {'tool_calls':[tool('app_operation',{'operation':'profile.update','arguments':body})]}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat({**request(dataset),'message':'Set my theme to dark','apply_changes':True})
    assert result['service_changes']==['profile.update'] and len(called)==1
    assert accounts.me()['preferences']['theme']=='dark'


def test_navigation_and_workspace_tools_available_on_preparation(dataset,configured,monkeypatch):
    def provider(messages,tools,*rest):
        assert {'workspace_metadata','open_app','run_analysis','app_capabilities'} <= {item['function']['name'] for item in tools}
        return {'tool_calls':[tool('open_app',{'settings':'preferences','title':'내 화면 설정'})]}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat({**request(dataset),'apply_changes':True})
    assert result['proposals'][0]['type']=='app_action'
    assert result['proposals'][0]['execution']=='apply'


def test_personal_settings_from_readonly_board_keep_asset_changes_disabled(dataset,configured,monkeypatch):
    profile=accounts.me();body={k:profile[k] for k in ['display_name','preferences','revision']};body['preferences']['theme']='dark'
    def provider(messages,tools,*rest):
        names={item['function']['name'] for item in tools}
        assert 'apply_visualization' not in names and 'open_app' in names
        return {'tool_calls':[tool('app_operation',{'operation':'profile.update','arguments':body})]}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat({**request(dataset),'message':'Change my theme','app_changes':True,'apply_changes':False})
    assert result['service_changes']==['profile.update']


def test_empty_preparation_context_can_use_app_tools(dataset,configured,monkeypatch):
    monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':[tool('open_app',{'settings':'profile'})]})
    result=agent.chat({**request(dataset),'apply_changes':True,'context':{'page':'preparation','dataset_id':dataset,'preparation':{'recipe':{'name':'Unconfigured','mode':'gui','steps':[],'expected_version':dataset},'selected_node':'source'}}})
    storage.authorize_payload(result)
    assert result['proposals'][0]['app_action']['settings']=='profile'


def test_profile_patch_preserves_unspecified_preferences(dataset):
    current=accounts.me()
    initial={k:current[k] for k in ['display_name','preferences','revision']}
    initial['preferences']={**initial['preferences'],'language':'ja','timezone':'Asia/Tokyo','navigation_position':'left'}
    saved=accounts.update_me(accounts.ProfileUpdate(**initial))
    result=execute(OperationRequest(operation='profile.update',arguments={'revision':saved['revision'],'preferences':{'theme':'dark'}}),apply_changes=True)['result']
    assert result['preferences']=={**saved['preferences'],'theme':'dark'}
    assert result['display_name']==saved['display_name']


def test_workspace_analysis_does_not_apply_unrelated_selected_source_filters(dataset,configured,monkeypatch):
    other=storage.save('other source',pd.DataFrame({'revenue':[1.,2.,3.,4.,5.,6.]}))['id']
    calls=[]
    def submit(args):
        calls.append(args)
        return {'id':'other-analysis','kind':'analysis','status':'queued','dataset_id':other,'method':'descriptive'}
    monkeypatch.setattr(agent,'submit_analysis',submit)
    monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':[tool('run_analysis',{'dataset_id':other,'config':{'method':'descriptive','features':['revenue']}})]})
    result=agent.chat({**request(dataset),'apply_changes':True,'continue_analysis':True,'context':{'page':'dashboard','dataset_id':dataset,'filters':[{'column':'group','operator':'in','values':['a']}]}})
    assert calls and calls[0].dataset_id==other and calls[0].filters==[]
    assert result['continuation']['job_ids']==['other-analysis']
