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

def test_metadata_continues_when_one_listed_source_disappears(dataset,monkeypatch):
    from app.features.agent_support import context
    other=storage.save('unavailable',pd.DataFrame({'x':[1]}))['id']
    original=context.overview
    def read(identifier,**kwargs):
        if identifier==other:raise HTTPException(404,'private diagnostic must not escape')
        return original(identifier,**kwargs)
    monkeypatch.setattr(context,'overview',read)
    result=workspace_metadata(WorkspaceMetadata(limit=20))
    assert [row['dataset_id'] for row in result['datasets']]==[dataset]
    assert result['unavailable_datasets']==[{'dataset_id':other,'status':404}]
    assert result['total']==2 and result['next_offset'] is None
    assert 'private diagnostic' not in json.dumps(result)

def test_overview_handles_missing_statistics_without_inventing_valid_counts(monkeypatch):
    from app.features.agent_support import context
    monkeypatch.setattr(storage,'get',lambda _: {'name':'old','rows':10,'columns':[{'name':'unknown','dtype':'DOUBLE','unique':None,'missing':None},{'name':'known','dtype':'DOUBLE','unique':3,'missing':2}],'summary':[]})
    monkeypatch.setattr(storage,'resolve_identifier',lambda _: 'version')
    result=context.overview('old')
    assert result['columns'][0]['name']=='known'
    assert result['columns'][0]['non_null_count']==8
    assert result['columns'][1]['non_null_count'] is None

def test_failed_service_response_cannot_become_a_saved_change(dataset,monkeypatch):
    from app.features.agent_support import app_tools
    from starlette.responses import JSONResponse,Response
    for status in [302,409,503]:
        monkeypatch.setattr(app_tools,'registry',lambda:{'fixture':app_tools.Operation(app_tools.Empty,lambda _:JSONResponse({'private':'secret-body'},status_code=status),write=True)})
        with pytest.raises(HTTPException) as failure:execute(OperationRequest(operation='fixture'),apply_changes=True)
        assert 'secret-body' not in str(failure.value.detail)
    monkeypatch.setattr(app_tools,'registry',lambda:{'fixture':app_tools.Operation(app_tools.Empty,lambda _:Response(status_code=204),write=True)})
    assert execute(OperationRequest(operation='fixture'),apply_changes=True)['result'] is None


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
    for category in ('classification','patterns','dimension_reduction'):
        assert open_app(OpenApp(page='statistics',analysis_category=category))['app_action']['analysis_category']==category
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

def test_background_operation_returns_submission_receipt_not_finished_analysis(dataset,configured,monkeypatch):
    from app.features.agent_support import app_tools
    monkeypatch.setattr(app_tools,'execute',lambda *a,**k:{'operation':'sql.test','changed':True,'result':{'id':'job-fixture','kind':'connector_query_preview','status':'queued'}})
    monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':[tool('app_operation',{'operation':'sql.test','arguments':{'connection':'fixture','sql':'SELECT 1'}})]})
    result=agent.chat({**request(dataset),'app_changes':True})
    assert result['service_jobs']==[{'id':'job-fixture','kind':'connector_query_preview','status':'queued'}]
    assert result['service_changes']==['sql.test']
    assert not result['analysis_jobs']

def test_agent_sql_replay_reuses_the_persisted_child_job(dataset,monkeypatch):
    import time
    from app import agent_runs,jobs
    from app.features.connections.query import execution
    calls=[];authorized=[]
    monkeypatch.setattr(execution,'authorize',lambda spec:authorized.append(spec.connection))
    monkeypatch.setattr(execution,'run',lambda *args:calls.append(args) or {'columns':['x'],'rows':[[1]]})
    monkeypatch.setattr(agent_runs,'tool_key',lambda kind,payload:'fixture-sql-stable-key')
    args=OperationRequest(operation='sql.test',arguments={'connection':'fixture','sql':'SELECT 1 AS x'})
    first=execute(args,apply_changes=True)['result']
    second=execute(args,apply_changes=True)['result']
    assert first['id']==second['id']
    until=time.monotonic()+5
    while jobs.get(first['id'])['status'] in {'queued','running'} and time.monotonic()<until:time.sleep(.01)
    assert jobs.get(first['id'])['status']=='succeeded'
    assert len(calls)==1 and authorized==['fixture','fixture']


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


def test_sql_and_source_tools_preserve_tested_connection_revision(dataset,monkeypatch):
    from app import connectors,managed_sources
    seen=[]
    monkeypatch.setattr('app.features.connections.query.execution.authorize',lambda spec:None)
    monkeypatch.setattr(connectors,'submit_query',lambda spec,idempotency_key=None:seen.append(('sql.import',spec.model_dump())) or {'id':'submitted-sql','status':'queued'})
    monkeypatch.setattr(managed_sources,'create',lambda spec:seen.append(('sources.create',spec.model_dump())) or {'id':'registered-source','status':'idle','current_version_id':None})
    for operation in ['sql.import','sources.create']:
        schema=capabilities(CapabilityRequest(operation=operation))['input_schema']
        assert 'expected_connection_revision' in schema['properties']
        result=execute(OperationRequest(operation=operation,arguments={'connection':'fixture','name':'Tested SQL','sql':'SELECT 1','expected_connection_revision':7}),apply_changes=True)
        assert result['changed'] and seen[-1][1]['expected_connection_revision']==7
    assert 'connection_revision' in capabilities(CapabilityRequest())['usage']
    assert 'configuration only' in agent.SYSTEM


def test_agent_discovery_uses_same_saved_model_boundary(dataset,monkeypatch):
    from app import ai_models
    seen=[]
    monkeypatch.setattr(ai_models,'discover_models',lambda spec:seen.append(spec.model_dump()) or {'models':['actual-returned-model']})
    result=execute(OperationRequest(operation='ai.models.discover',arguments={'model_id':'saved-model','base_url':'https://provider.example/v1'}),apply_changes=False)
    assert not result['changed'] and result['result']['models']==['actual-returned-model']
    assert seen[0]['model_id']=='saved-model'
    with pytest.raises(ValueError,match='credentials'):
        execute(OperationRequest(operation='ai.models.discover',arguments={'base_url':'https://provider.example/v1','api_key':'do-not-send'}),apply_changes=False)


def test_sql_preview_receipt_exposes_revision_and_schema_without_observations(dataset):
    import time
    from app import jobs
    job=jobs.submit('connector_query_preview',lambda:{'connection_revision':7,'columns':['private_name'],'schema':[{'name':'private_name','dtype':'VARCHAR'}],'rows':[{'private_name':'PRIVATE_ROW_MUST_NOT_LEAVE'}],'truncated':False,'parameters':{'secret':'PRIVATE_PARAMETER'},'executed_at':'2026-11-08','timezone':'UTC'})
    for _ in range(200):
        current=jobs.get(job['id'])
        if current['status'] in ['succeeded','failed']:break
        time.sleep(.02)
    assert current['status']=='succeeded'
    result=execute(OperationRequest(operation='jobs.read',arguments={'identifier':job['id']}),apply_changes=False)['result']
    assert result['sql_preview']['connection_revision']==7 and result['sql_preview']['preview_rows']==1
    assert result['sql_preview']['columns']==['private_name']
    assert 'PRIVATE_ROW' not in json.dumps(result) and 'PRIVATE_PARAMETER' not in json.dumps(result)


def test_members_can_read_ai_policy_but_not_update_and_secrets_stay_in_ui(dataset, monkeypatch):
    monkeypatch.setattr(accounts, 'is_admin', lambda: False)
    names = {item['operation'] for item in capabilities(CapabilityRequest())['operations']}
    assert {'ai.policy.read', 'ai.models.read', 'ai.models.create', 'ai.models.update', 'ai.models.discover'} <= names
    assert 'ai.policy.update' not in names
    result = execute(OperationRequest(operation='ai.policy.read'), apply_changes=False)
    assert result['result']['can_manage'] is False
    with pytest.raises(HTTPException) as denied:
        execute(OperationRequest(operation='ai.policy.update'), apply_changes=True)
    assert denied.value.status_code == 403
    with pytest.raises(ValueError, match='credentials'):
        execute(OperationRequest(operation='ai.models.discover', arguments={'scope':'workspace', 'base_url':'https://models.example', 'api_key':'secret'}), apply_changes=False)
    assert open_app(OpenApp(settings='operations'))['app_action']['settings'] == 'operations'


def test_administrator_settings_reads_follow_permissions_and_mode(dataset,monkeypatch):
    from app import activity

    activity.record('query','/api/datasets/{id}','200',3)
    active=execute(OperationRequest(operation='activity.read',arguments={'limit':1}),apply_changes=False)
    assert active['result']['events'][0]['operation']=='/api/datasets/{id}'
    assert execute(OperationRequest(operation='operations.capacity'),apply_changes=False)['result']['scope']=='local_process'
    assert execute(OperationRequest(operation='environment.read'),apply_changes=False)['result']['authentication']=='local'
    assert execute(OperationRequest(operation='logs.cleanup_preview'),apply_changes=False)['result']['dry_run']
    assert not capabilities(CapabilityRequest(operation='operations.status'))['available_in_current_mode']
    assert 'activity' in capabilities(CapabilityRequest())['available_settings']

    monkeypatch.setattr(accounts,'is_admin',lambda:False)
    for operation in ('activity.read','audit.read','operations.capacity','logs.cleanup_preview','sources.builds'):
        with pytest.raises(HTTPException) as denied:
            execute(OperationRequest(operation=operation),apply_changes=False)
        assert denied.value.status_code==403
    assert 'activity' not in capabilities(CapabilityRequest())['available_settings']
    with pytest.raises(HTTPException) as denied:
        execute(OperationRequest(operation='reports.deliveries',arguments={'all_users':True}),apply_changes=False)
    assert denied.value.status_code==403


def test_agent_asset_recovery_uses_current_revision(dataset):
    from app import assets

    board=assets.save_local('board','Previous',[],None)
    board=assets.save_local('board','Current',[],board['revision'])
    target={'kind':'dashboard','identifier':'board'}
    history=execute(OperationRequest(operation='assets.history',arguments=target),apply_changes=False)['result']
    assert len(history)==1 and 'content' not in history[0]
    restore=OperationRequest(operation='assets.restore_version',arguments={**target,'version_id':history[0]['id'],'revision':board['revision']})
    with pytest.raises(HTTPException) as disabled:
        execute(restore,apply_changes=False)
    assert disabled.value.status_code==403
    restored=execute(restore,apply_changes=True)['result']
    assert restored['name']=='Previous'
    with pytest.raises(HTTPException) as conflict:
        execute(restore,apply_changes=True)
    assert conflict.value.status_code==409
    assets.delete('dashboard','board',assets.DeleteSpec(revision=restored['revision']))
    mine=execute(OperationRequest(operation='assets.trash'),apply_changes=False)['result']
    assert [entry['asset_id'] for entry in mine]==['board']
    assert execute(OperationRequest(operation='assets.restore',arguments=target),apply_changes=True)['result']['restored']


def test_connection_test_receipts_are_scoped_and_replay_safe(dataset,monkeypatch):
    import time
    from app import agent_runs,jobs
    from app.features.connections import probes,repository,schemas

    row=repository.save(schemas.ConnectionSpec(alias='fixture',kind='https',settings={'base_url':'https://example.invalid'}))
    calls=[]
    monkeypatch.setattr(probes,'probe',lambda *args:calls.append(True) or 'verified metadata')
    monkeypatch.setattr(agent_runs,'tool_key',lambda kind,payload:'same-connection-test-request')
    args=OperationRequest(operation='connections.test',arguments={'identifier':'fixture','spec':{'revision':row['revision']}})
    first=execute(args,apply_changes=True)['result']
    assert first['id']==execute(args,apply_changes=True)['result']['id']
    for _ in range(200):
        if jobs.get(first['id'])['status'] not in {'queued','running'}:break
        time.sleep(.02)
    read=OperationRequest(operation='jobs.read',arguments={'identifier':first['id']})
    status=execute(read,apply_changes=False)['result']
    assert status['status']=='succeeded' and status['connection_test']=={'ok':True,'revision':1,'scope':'verified metadata'}
    assert calls==[True]
    assert 'example.invalid' not in json.dumps(status)
    monkeypatch.setattr(accounts,'is_admin',lambda:False)
    with pytest.raises(HTTPException) as denied:
        execute(read,apply_changes=False)
    assert denied.value.status_code==403


def test_saved_table_import_checks_scope_and_uses_the_durable_queue(dataset,monkeypatch):
    import time
    from app import agent_runs,connectors,jobs

    monkeypatch.setattr(connectors,'config',lambda:{'fixture':{'kind':'postgres','tables':['public.allowed']}})
    monkeypatch.setattr(agent_runs,'tool_key',lambda kind,payload:'same-table-import-request')
    calls=[]
    def run(arguments):
        calls.append(arguments)
        return {'id':dataset}
    monkeypatch.setattr(connectors,'import_postgres',run)
    params={'connection':'fixture','table':'public.allowed','name':'Allowed table'}
    args=OperationRequest(operation='connections.import_table',arguments=params)
    with pytest.raises(HTTPException) as denied:
        execute(OperationRequest(operation=args.operation,arguments={**params,'table':'public.restricted'}),apply_changes=True)
    assert denied.value.status_code==403
    first=execute(args,apply_changes=True)['result']
    assert first['id']==execute(args,apply_changes=True)['result']['id']
    for _ in range(200):
        if jobs.get(first['id'])['status'] not in {'queued','running'}:break
        time.sleep(.02)
    status=execute(OperationRequest(operation='jobs.read',arguments={'identifier':first['id']}),apply_changes=False)
    assert status['result']['dataset_id']==dataset
    assert len(calls)==1 and calls[0]['table']=='public.allowed'


def test_smtp_check_requires_explicit_action_and_empty_credentials_cannot_clear_saved_values(dataset,monkeypatch):
    from app import report_delivery

    monkeypatch.setattr(report_delivery,'check_smtp',lambda:{'connected':True,'message_sent':False})
    check=OperationRequest(operation='smtp.check')
    with pytest.raises(HTTPException) as disabled:
        execute(check,apply_changes=False)
    assert disabled.value.status_code==403
    assert execute(check,apply_changes=True)['result']=={'connected':True,'message_sent':False}
    with pytest.raises(ValueError,match='credentials'):
        execute(OperationRequest(operation='smtp.update',arguments={'password':''}),apply_changes=True)


def test_source_asset_does_not_become_a_fake_job_receipt(dataset,configured,monkeypatch):
    from app.features.agent_support import app_tools

    operation='sources.create_from_preparation'
    monkeypatch.setattr(app_tools,'execute',lambda *args,**kwargs:{'operation':operation,'changed':True,'result':{'id':'renewable-fixture','status':'succeeded'}})
    monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':[tool('app_operation',{'operation':operation,'arguments':{'dataset_id':dataset}})]})
    result=agent.chat({**request(dataset),'app_changes':True})
    assert result['service_changes']==[operation]
    assert 'service_jobs' not in result
    assert all(ref['kind']!='job' for ref in result['task_references']['references'])


def test_cluster_operations_enforced_at_dispatch(dataset, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    for name, operation in registry().items():
        if operation.cluster_only:
            with pytest.raises(HTTPException) as error:
                execute(OperationRequest(operation=name), apply_changes=True)
            assert error.value.status_code == 409
