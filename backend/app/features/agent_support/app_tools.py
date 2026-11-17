"""Typed app operations: reuse authorization, revisions and audit in existing services."""
from dataclasses import dataclass
from typing import Any, Literal, Union
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, create_model

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Empty(Strict): pass
class CapabilityRequest(Strict):
    operation: str = Field(default='',max_length=100)
class OperationRequest(Strict):
    operation: str = Field(min_length=1,max_length=100)
    arguments: dict[str,Any] = Field(default_factory=dict)
class WorkspaceMetadata(Strict):
    offset:int=Field(default=0,ge=0)
    limit:int=Field(default=8,ge=1,le=20)
class Identifier(Strict):
    identifier:str=Field(min_length=1,max_length=200)
class AccountSearch(Strict):
    search:str=Field(default='',max_length=200)
    offset:int=Field(default=0,ge=0)
    limit:int=Field(default=30,ge=1,le=100)
class ScheduleSearch(Strict):
    all_users:bool=False
    search:str=Field(default='',max_length=200)
class OpenApp(Strict):
    dialog:Literal['','delete_dataset','delete_dashboard']=''
    title:str=Field(default='Open app',min_length=1,max_length=120)
    page:Literal['management','data','modeler','relationships','builder','dashboard','statistics','mining','home']='management'
    settings:Literal['','profile','preferences','models','my-assets','reports','connections','builds','environment','accounts','language','smtp','operations','activity','audit','assets','retention']=''
    dataset_id:str|None=Field(default=None,max_length=200)
    board_id:str|None=Field(default=None,max_length=200)
    analysis_category:Literal['','guide','descriptive','testing','relationships','prediction','temporal','clustering','anomalies','survival','classification','patterns','dimension_reduction','optimization','history']=''

@dataclass(frozen=True)
class Operation:
    model:type[BaseModel]
    call:Any
    admin:bool=False
    write:bool=False

def with_spec(name,model):
    return create_model(name,__base__=Identifier,spec=(model,...))

def profile_patch_model():
    from ...accounts import Preferences
    preferences=create_model('PreferencePatch',__base__=Strict,**{name:(Union[field.annotation,None],None) for name,field in Preferences.model_fields.items()})
    return create_model('ProfilePatch',__base__=Strict,revision=(int,Field(ge=1)),display_name=(str|None,None),preferences=(preferences,Field(default_factory=preferences)))

def update_profile(patch):
    from ... import accounts
    current=accounts.me()
    changes=patch.model_dump(exclude_unset=True)
    body={key:current[key] for key in ('display_name','preferences','revision')}
    body.update({key:value for key,value in changes.items() if key!='preferences'})
    body['preferences']={**current['preferences'],**changes.get('preferences',{})}
    return accounts.update_me(accounts.ProfileUpdate.model_validate(body))

def submit_sql_task(spec,preview=False):
    from ... import agent_runs,connectors
    from ..connections.query.execution import authorize,run
    authorize(spec)
    kind='connector_query_preview' if preview else 'connector_query'
    payload={'spec':spec.model_dump()}
    key=agent_runs.tool_key(kind,payload)
    if not key:return connectors.test_query(spec,idempotency_key=None) if preview else connectors.submit_query(spec,idempotency_key=None)
    return agent_runs.submit_once(kind,payload,key,run,(spec.model_dump(),True) if preview else (spec.model_dump(),))

def read_job(args):
    from ... import jobs
    job=jobs.get(args.identifier)
    public={key:job[key] for key in ('id','kind','status','created_at','progress','dataset_id') if key in job}
    if job['kind']=='connector_query_preview' and job['status']=='succeeded':
        value=(job.get('result') or {}).get('value') or {}
        # SQL confirmation needs schema/revision, never raw preview observations.
        public['sql_preview']={key:value[key] for key in ('connection_revision','columns','schema','truncated','executed_at','timezone') if key in value}
        public['sql_preview']['preview_rows']=len(value.get('rows') or [])
    return public


def registry():
    from ... import accounts, assets, activity, localization, ai_models, ai_policy, report_delivery, managed_sources, models, jobs, analysis_runs, connectors
    from ..connections import repository as connections, schemas
    from ..relationships import service as relations
    from ..relationships.schemas import Graph
    from ..dashboards.service import get_dashboards
    def listing():
        return {'connections':[connections.public(row) for row in connections.rows()],'types':schemas.catalog()}
    return {
        'jobs.read':Operation(Identifier,read_job),
        'models.read':Operation(Empty,lambda a:models.list_models(limit=100,offset=0)),
        'models.detail':Operation(Identifier,lambda a:models.read_model(a.identifier)),
        'models.predict':Operation(with_spec('ModelPredict',models.PredictBody),lambda a:models.submit_prediction(a.identifier,a.spec),write=True),
        'analysis.simulate':Operation(with_spec('AnalysisSimulate',analysis_runs.ScenarioRequest),lambda a:analysis_runs.simulate_run(a.identifier,a.spec)),
        'sql.test':Operation(connectors.QuerySpec,lambda a:submit_sql_task(a,True),write=True),
        'sql.import':Operation(connectors.QuerySpec,submit_sql_task,write=True),
        'profile.read':Operation(Empty,lambda a:accounts.me()),
        'profile.update':Operation(profile_patch_model(),update_profile,write=True),
        'language.read':Operation(Empty,lambda a:localization.get_settings(),admin=True),
        'language.update':Operation(localization.Update,localization.update_settings,admin=True,write=True),
        'assets.policy.read':Operation(Empty,lambda a:assets.get_policy()),
        'assets.policy.update':Operation(assets.Policy,assets.update_policy,admin=True,write=True),
        'logs.policy.read':Operation(Empty,lambda a:activity.get_policy(),admin=True),
        'logs.policy.update':Operation(activity.PolicyUpdate,activity.set_policy,admin=True,write=True),
        'ai.models.discover':Operation(ai_models.DiscoverModels,ai_models.discover_models),
        'ai.models.read':Operation(Empty,lambda a:ai_models.list_models()),
        'ai.models.create':Operation(ai_models.ModelSettings,ai_models.create_model,write=True),
        'ai.models.update':Operation(with_spec('ModelUpdate',ai_models.ModelSettings),lambda a:ai_models.update_model(a.identifier,a.spec),write=True),
        'ai.models.probe':Operation(Identifier,lambda a:ai_models.reprobe_model(a.identifier),write=True),
        'ai.policy.read':Operation(Empty,lambda a:ai_policy.get_policy(),admin=True),
        'ai.policy.update':Operation(ai_policy.Policy,ai_policy.put_policy,admin=True,write=True),
        'connections.available':Operation(Empty,lambda a:connectors.catalog()),
        'connections.read':Operation(Empty,lambda a:listing(),admin=True),
        'connections.save':Operation(schemas.ConnectionSpec,connections.save,admin=True,write=True),
        'accounts.read':Operation(AccountSearch,lambda a:accounts.members(**a.model_dump()),admin=True),
        'accounts.create':Operation(accounts.MemberCreate,accounts.create_member,admin=True,write=True),
        'accounts.update':Operation(with_spec('AccountUpdate',accounts.MemberUpdate),lambda a:accounts.update_member(a.identifier,a.spec),admin=True,write=True),
        'smtp.read':Operation(Empty,lambda a:report_delivery.get_smtp(),admin=True),
        'smtp.update':Operation(report_delivery.SMTPSettings,report_delivery.put_smtp,admin=True,write=True),
        'reports.read':Operation(ScheduleSearch,lambda a:report_delivery.schedules(**a.model_dump())),
        'reports.save':Operation(with_spec('ReportSave',report_delivery.Schedule),lambda a:report_delivery.save_schedule(a.identifier,a.spec),write=True),
        'relationships.read':Operation(Empty,lambda a:relations.read()),
        'relationships.save':Operation(Graph,relations.save,write=True),
        'dashboards.read':Operation(Empty,lambda a:get_dashboards()),
        'sources.create':Operation(managed_sources.Create,managed_sources.create,write=True),
        'sources.read':Operation(Empty,lambda a:managed_sources.listing()),
        'sources.detail':Operation(Identifier,lambda a:managed_sources.detail(a.identifier)),
        'sources.schedule':Operation(with_spec('SourceSchedule',managed_sources.Schedule),lambda a:managed_sources.schedule(a.identifier,a.spec),write=True),
        'sources.refresh':Operation(Identifier,lambda a:managed_sources.refresh(a.identifier),write=True),
        'datasets.rename':Operation(with_spec('DatasetRename',assets.Rename),lambda a:assets.rename(a.identifier,a.spec),admin=True,write=True),
    }

def capabilities(args):
    from ... import accounts
    admin=accounts.is_admin()
    operations=registry()
    if args.operation:
        operation=operations.get(args.operation)
        if operation is None:raise ValueError('Unknown app operation')
        if operation.admin and not admin:raise HTTPException(403,'Administrator permission required.')
        return {'operation':args.operation,'writes':operation.write,'administrator':operation.admin,'input_schema':operation.model.model_json_schema()}
    return {'operations':[{'operation':name,'writes':item.write,'administrator':item.admin} for name,item in operations.items() if admin or not item.admin],
            'pages':OpenApp.model_json_schema()['properties'],
            'other_tools':'Charts, analyses, preparation, metadata, relationships and metrics use dedicated tools. open_app opens every menu/settings section; uploads, secrets and destructive confirmations use the existing UI.',
            'usage':'Read an operation input_schema before execution. Writes require explicit user intent. Keep current revision; do not overwrite a conflict. After sql.test, use jobs.read to inspect sql_preview schema/revision (raw rows are excluded), then carry connection_revision as expected_connection_revision into sql.import or sources.create. A connection conflict requires a new SQL test. sources.create registers an online source; call sources.refresh for its first build and inspect the submitted job before claiming data is ready. Never request passwords/tokens in chat; open the settings form for credentials.'}

def _secrets(value):
    if isinstance(value,dict):
        return any((key.lower() in {'password','api_key','secrets','token','credential','credentials'} and item not in (None,'',{},[])) or _secrets(item) for key,item in value.items())
    return isinstance(value,list) and any(_secrets(item) for item in value)

def execute(args, *, apply_changes):
    from ... import accounts
    accounts.ensure_member()
    operation=registry().get(args.operation)
    if operation is None:raise ValueError('Unknown app operation')
    if operation.admin:accounts.require_admin()
    if operation.write and not apply_changes:raise HTTPException(403,'Requested app changes are disabled.')
    if _secrets(args.arguments):raise ValueError('Enter credentials in the settings UI, never through agent tools.')
    value=operation.model.model_validate(args.arguments)
    result=operation.call(value)
    if isinstance(result,BaseModel):result=result.model_dump(mode='json')
    # Service endpoints return public settings/asset metadata; never serialize responses/credentials.
    from starlette.responses import Response
    if isinstance(result,Response):
        if result.status_code>=300:raise HTTPException(result.status_code if result.status_code>=400 else 502,'The app operation did not succeed.')
        import json
        result=json.loads(result.body) if result.body else None
    return {'operation':args.operation,'changed':operation.write,'result':result}

def workspace_metadata(args):
    from ... import storage
    from .context import overview
    datasets=storage.list_datasets()
    selected=datasets[args.offset:args.offset+args.limit]
    available=[];unavailable=[]
    for item in selected:
        try:available.append(overview(item['id'],limit=6))
        except HTTPException as error:
            if error.status_code not in {403,404,409,410}:raise
            unavailable.append({'dataset_id':item['id'],'status':error.status_code})
    return {'datasets':available,'unavailable_datasets':unavailable, 'total':len(datasets),'offset':args.offset,
            'next_offset':args.offset+args.limit if args.offset+args.limit<len(datasets) else None,
            'scope':'All authorized workspace datasets, paginated; cached aggregate statistics only. Use dataset_metadata search/offset for ALL columns; never assume hidden columns or datasets are absent.'}

def open_app(args):
    from ... import accounts,storage
    from ..dashboards.service import get_dashboards
    accounts.ensure_member()
    if args.settings in {'connections','builds','environment','accounts','language','smtp','operations','activity','audit','assets','retention'}:accounts.require_admin()
    if args.dialog:
        accounts.require_admin()
        if args.dialog=='delete_dataset' and not args.dataset_id:raise ValueError('Dataset required for deletion preview')
        if args.dialog=='delete_dashboard' and not args.board_id:raise ValueError('Dashboard required for deletion preview')
    if args.dataset_id:storage.get(args.dataset_id)
    if args.board_id and not any(board['id']==args.board_id for board in get_dashboards()):raise HTTPException(404,'Dashboard unavailable.')
    return {'type':'app_action','title':args.title,'reason':'Requested application navigation','dataset_id':args.dataset_id, 'charts':[], 'execution':'apply','app_action':args.model_dump()}
