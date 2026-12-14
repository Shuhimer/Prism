"""Typed app operations: reuse authorization, revisions and audit in existing services."""
from dataclasses import dataclass
from typing import Any, Literal, Union
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, create_model
from .analysis_guidance import AnalysisGuidanceAnswers, handoff as analysis_handoff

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
class Page(Strict):
    offset:int=Field(default=0,ge=0)
    limit:int=Field(default=30,ge=1,le=100)
class ModelPage(Page):
    limit:int=Field(default=100,ge=1,le=100)
class AccountSearch(Page):
    search:str=Field(default='',max_length=200)
class ActivitySearch(Page):
    subject:str=Field(default='',max_length=200)
class AnalysisSearch(Page):
    dataset_id:str|None=Field(default=None,max_length=200)
class AnalysisPair(Strict):
    left:str=Field(min_length=1,max_length=200)
    right:str=Field(min_length=1,max_length=200)
class ScheduleSearch(Strict):
    all_users:bool=False
    search:str=Field(default='',max_length=200)
class DeliverySearch(Strict):
    offset:int=Field(default=0,ge=0)
    all_users:bool=False
class TrashSearch(Page):
    mine:bool=True
class AssetIdentifier(Identifier):
    kind:Literal['dashboard','dataset','managed_source']
class AssetVersion(AssetIdentifier):
    version_id:str=Field(min_length=1,max_length=200)
    revision:int|None=Field(default=None,ge=1)
class OpenApp(Strict):
    dialog:Literal['','delete_dataset','delete_dashboard']=''
    title:str=Field(default='Open app',min_length=1,max_length=120)
    page:Literal['management','data','modeler','relationships','builder','dashboard','statistics','mining','home']='management'
    settings:Literal['','profile','preferences','models','my-assets','reports','connections','builds','environment','accounts','language','smtp','operations','activity','audit','assets','retention']=''
    dataset_id:str|None=Field(default=None,max_length=200)
    board_id:str|None=Field(default=None,max_length=200)
    analysis_category:Literal['','guide','descriptive','testing','relationships','prediction','temporal','clustering','anomalies','survival','classification','patterns','dimension_reduction','optimization','history']=''
    analysis_guidance:AnalysisGuidanceAnswers|None=Field(default=None,description='Active-path answers returned by analysis_guidance.')
    analysis_method:str|None=Field(default=None,min_length=1,max_length=80,description='Exact guide recommendation to open for setup on the specified dataset.')

@dataclass(frozen=True)
class Operation:
    model:type[BaseModel]
    call:Any
    admin:bool=False
    write:bool=False
    cluster_only:bool=False
    requires_apply:bool=False

class AppOperationUncertain(RuntimeError):pass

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

def submit_connection_test(args):
    from ... import agent_runs
    from ..connections import api, probes
    probes.authorize(args.identifier,args.spec.revision)
    payload={'alias':args.identifier,'revision':args.spec.revision}
    key=agent_runs.tool_key('connection_test',payload)
    if not key:return api.test(args.identifier,args.spec)
    return agent_runs.submit_once('connection_test',payload,key,probes.run,(payload,))

def submit_snapshot(spec):
    from ... import agent_runs,connectors,lake_connectors
    entry=connectors.config().get(spec.connection)
    if not entry:raise HTTPException(422,'Select a registered connection.')
    source_kind=entry['kind']
    if isinstance(spec,connectors.S3Import):
        kind,submit,run=('connector_s3',connectors.submit_s3,connectors.import_s3) if source_kind=='s3' else ('connector_object',connectors.submit_object,connectors.import_object)
    elif source_kind=='postgres':
        kind,submit,run='connector_postgres',connectors.submit_postgres,connectors.import_postgres
    elif source_kind=='jdbc':
        kind,submit,run='connector_jdbc',connectors.submit_jdbc,connectors.import_jdbc
    elif source_kind in connectors.SQL_KINDS:
        kind,submit,run='connector_sql',connectors.submit_sql,connectors.import_relational
    else:
        kind,submit,run='connector_table',connectors.submit_table,lake_connectors.import_table
    connectors.authorize_snapshot(spec,kind)
    arguments=spec.model_dump()
    payload={'spec':arguments}
    key=agent_runs.tool_key(kind,payload)
    if not key:return submit(spec,idempotency_key=None)
    return agent_runs.submit_once(kind,payload,key,run,(arguments,))

def read_job(args):
    from ... import accounts,jobs,storage
    job=jobs.get(args.identifier)
    public={key:job[key] for key in ('id','kind','status','created_at','progress','dataset_id') if key in job}
    result=job.get('result') or {}
    if result.get('dataset_id'):
        try:
            storage.get(result['dataset_id'])
        except HTTPException as error:
            if error.status_code not in {403,404,409,410}:raise
        else:
            public['dataset_id']=result['dataset_id']
    if job['kind']=='connector_query_preview' and job['status']=='succeeded':
        value=result.get('value') or {}
        # SQL confirmation needs schema/revision, never raw preview observations.
        public['sql_preview']={key:value[key] for key in ('connection_revision','columns','schema','truncated','executed_at','timezone') if key in value}
        public['sql_preview']['preview_rows']=len(value.get('rows') or [])
    if job['kind']=='connection_test':
        accounts.require_admin()
        if job['status']=='succeeded':
            value=result.get('value') or {}
            public['connection_test']={key:value[key] for key in ('ok','revision','scope') if key in value}
    return public

def read_deliveries(args):
    from ... import report_delivery
    # SMTP diagnostics may come from the remote server. Only return receipt metadata.
    return [{key:value for key,value in row.items() if key!='error'} for row in report_delivery.deliveries(**args.model_dump())]


def registry():
    from ... import accounts, assets, activity, localization, ai_models, ai_policy, report_delivery, managed_sources, models, analysis_runs, connectors, dataset_context
    from ...cluster import metrics as operations
    from ..connections import api as connections_api, repository as connections, schemas
    from ..relationships import service as relations
    from ..relationships.schemas import Graph
    from ..dashboards.service import get_dashboards
    from ..datasets import renewable
    return {
        'jobs.read':Operation(Identifier,read_job),
        'models.read':Operation(ModelPage,lambda a:models.list_models(**a.model_dump())),
        'models.detail':Operation(Identifier,lambda a:models.read_model(a.identifier)),
        'models.predict':Operation(with_spec('ModelPredict',models.PredictBody),lambda a:models.submit_prediction(a.identifier,a.spec),write=True),
        'analysis.history':Operation(AnalysisSearch,lambda a:analysis_runs.list_runs(**a.model_dump())),
        'analysis.compare':Operation(AnalysisPair,lambda a:analysis_runs.compare_runs(a.left,a.right)),
        'analysis.simulate':Operation(with_spec('AnalysisSimulate',analysis_runs.ScenarioRequest),lambda a:analysis_runs.simulate_run(a.identifier,a.spec)),
        'sql.test':Operation(connectors.QuerySpec,lambda a:submit_sql_task(a,True),write=True),
        'sql.import':Operation(connectors.QuerySpec,submit_sql_task,write=True),
        'profile.read':Operation(Empty,lambda a:accounts.me()),
        'profile.update':Operation(profile_patch_model(),update_profile,write=True),
        'language.read':Operation(Empty,lambda a:localization.get_settings(),admin=True),
        'language.update':Operation(localization.Update,localization.update_settings,admin=True,write=True),
        'assets.policy.read':Operation(Empty,lambda a:assets.get_policy()),
        'assets.policy.update':Operation(assets.Policy,assets.update_policy,admin=True,write=True),
        'assets.trash':Operation(TrashSearch,lambda a:assets.trash(**a.model_dump())),
        'assets.history':Operation(AssetIdentifier,lambda a:assets.history(a.kind,a.identifier)),
        'assets.restore':Operation(AssetIdentifier,lambda a:assets.restore_deleted(a.kind,a.identifier),write=True),
        'assets.restore_version':Operation(AssetVersion,lambda a:assets.restore_version(a.kind,a.identifier,a.version_id,assets.Revision(revision=a.revision)),write=True),
        'logs.policy.read':Operation(Empty,lambda a:activity.get_policy(),admin=True),
        'logs.policy.update':Operation(activity.PolicyUpdate,activity.set_policy,admin=True,write=True),
        'logs.cleanup_preview':Operation(Empty,lambda a:activity.preview(),admin=True),
        'activity.read':Operation(ActivitySearch,lambda a:activity.history(**a.model_dump()),admin=True),
        'audit.read':Operation(Page,lambda a:accounts.audit_list(**a.model_dump()),admin=True),
        'environment.read':Operation(Empty,lambda a:accounts.configuration(),admin=True),
        'operations.status':Operation(Empty,lambda a:operations.workspace_status(),cluster_only=True),
        'operations.capacity':Operation(Empty,lambda a:operations.capacity_status(),admin=True),
        'ai.models.discover':Operation(ai_models.DiscoverModels,ai_models.discover_models),
        'ai.models.read':Operation(Empty,lambda a:ai_models.list_models()),
        'ai.models.create':Operation(ai_models.ModelSettings,ai_models.create_model,write=True),
        'ai.models.update':Operation(with_spec('ModelUpdate',ai_models.ModelSettings),lambda a:ai_models.update_model(a.identifier,a.spec),write=True),
        'ai.models.probe':Operation(Identifier,lambda a:ai_models.reprobe_model(a.identifier),write=True),
        'ai.policy.read':Operation(Empty,lambda a:ai_policy.get_policy()),
        'ai.policy.update':Operation(ai_policy.Policy,ai_policy.put_policy,admin=True,write=True),
        'connections.available':Operation(Empty,lambda a:connectors.catalog()),
        'connections.read':Operation(Empty,lambda a:connections_api.listing(),admin=True),
        'connections.save':Operation(schemas.ConnectionSpec,connections.save,admin=True,write=True),
        'connections.test':Operation(with_spec('ConnectionTest',schemas.Revision),submit_connection_test,admin=True,write=True),
        'connections.import_table':Operation(create_model('TableSnapshot',__base__=(connectors.SqlImport,Strict)),submit_snapshot,write=True),
        'connections.import_object':Operation(create_model('ObjectSnapshot',__base__=(connectors.S3Import,Strict)),submit_snapshot,write=True),
        'accounts.read':Operation(AccountSearch,lambda a:accounts.members(**a.model_dump()),admin=True),
        'accounts.create':Operation(accounts.MemberCreate,accounts.create_member,admin=True,write=True,cluster_only=True),
        'accounts.update':Operation(with_spec('AccountUpdate',accounts.MemberUpdate),lambda a:accounts.update_member(a.identifier,a.spec),admin=True,write=True),
        'smtp.read':Operation(Empty,lambda a:report_delivery.get_smtp(),admin=True),
        'smtp.check':Operation(Empty,lambda a:report_delivery.check_smtp(),admin=True,requires_apply=True),
        'smtp.update':Operation(report_delivery.SMTPSettings,report_delivery.put_smtp,admin=True,write=True),
        'reports.read':Operation(ScheduleSearch,lambda a:report_delivery.schedules(**a.model_dump())),
        'reports.deliveries':Operation(DeliverySearch,read_deliveries),
        'reports.save':Operation(with_spec('ReportSave',report_delivery.Schedule),lambda a:report_delivery.save_schedule(a.identifier,a.spec),write=True),
        'relationships.read':Operation(Empty,lambda a:relations.read()),
        'relationships.save':Operation(Graph,relations.save,write=True),
        'dashboards.read':Operation(Empty,lambda a:get_dashboards()),
        'sources.create':Operation(managed_sources.Create,managed_sources.create,write=True),
        'sources.create_from_preparation':Operation(create_model('RenewablePreparation',__base__=(renewable.Create,Strict)),renewable.create,write=True),
        'sources.read':Operation(Empty,lambda a:managed_sources.listing()),
        'sources.detail':Operation(Identifier,lambda a:managed_sources.detail(a.identifier)),
        'sources.builds':Operation(Empty,lambda a:report_delivery.data_builds(),admin=True),
        'sources.schema_change':Operation(Identifier,lambda a:managed_sources.schema_change(a.identifier)),
        'sources.schedule':Operation(with_spec('SourceSchedule',managed_sources.Schedule),lambda a:managed_sources.schedule(a.identifier,a.spec),write=True),
        'sources.refresh':Operation(Identifier,lambda a:managed_sources.refresh(a.identifier),write=True),
        'datasets.rename':Operation(with_spec('DatasetRename',assets.Rename),lambda a:assets.rename(a.identifier,a.spec),admin=True,write=True),
        'datasets.input_status':Operation(Identifier,lambda a:dataset_context.input_status(a.identifier)),
        'datasets.semantics.read':Operation(Identifier,lambda a:dataset_context.get_semantics(a.identifier)),
        'datasets.semantics.save':Operation(with_spec('DatasetSemantics',dataset_context.Semantics),lambda a:dataset_context.put_semantics(a.identifier,a.spec),write=True),
    }

ADMIN_SETTINGS={'connections','builds','environment','accounts','language','smtp','activity','audit','assets','retention'}

def needs_approval(name, operation):
    """New mutations require confirmation unless deliberately classified as routine."""
    routine = {'profile.update', 'models.predict', 'sql.test', 'sql.import',
               'connections.import_table', 'connections.import_object',
               'sources.create_from_preparation', 'ai.models.probe'}
    return operation.requires_apply or (operation.write and (operation.admin or name not in routine))


def capabilities(args):
    from ... import accounts
    from ...cluster.context import enabled
    admin=accounts.is_admin()
    cluster=enabled()
    operations=registry()
    if args.operation:
        operation=operations.get(args.operation)
        if operation is None:raise ValueError('Unknown app operation')
        if operation.admin and not admin:raise HTTPException(403,'Administrator permission required.')
        return {'operation':args.operation,'writes':operation.write,'administrator':operation.admin,
                'requires_explicit_request':operation.write or operation.requires_apply,
                'requires_approval':needs_approval(args.operation, operation),
                'available_in_current_mode':cluster or not operation.cluster_only,'input_schema':operation.model.model_json_schema()}
    page_schema = OpenApp.model_json_schema()
    settings=page_schema['properties']['settings']['enum']
    return {'operations':[{'operation':name,'writes':item.write,'administrator':item.admin} for name,item in operations.items() if (admin or not item.admin) and (cluster or not item.cluster_only)],
            'available_settings':[section for section in settings if section and (admin or (section not in ADMIN_SETTINGS and (section!='operations' or cluster)))],
            'pages':page_schema['properties'], 'page_input_schema':page_schema,
            'other_tools':'Charts, analyses, preparation, metadata, relationships and metrics use dedicated tools. Open an available settings section with open_app. Use the existing UI for uploads, credential entry, destructive confirmations, manual email sends and report ownership transfer.',
            'usage':'Read an operation input_schema before execution. Writes require explicit user intent. Keep current revision; do not overwrite a conflict. For a new report schedule use an unused identifier and confirm intended dashboard and recipients with the user. Use jobs.read for a submitted connection test or SQL job. After sql.test, carry the sql_preview connection_revision into expected_connection_revision when calling sql.import or sources.create. A connection conflict requires a new SQL test. sources.create registers an online source; call sources.refresh for its first build and inspect the submitted job before claiming data is ready. Never request passwords/tokens in chat; open the settings form for credentials.'}

def _secrets(value):
    if isinstance(value,dict):
        secret_fields={'password','api_key','token','dsn','jdbc_url','connection_string','access_key_id',
                       'secret_access_key','session_token','credential','credentials'}
        return any((key.lower() in secret_fields and item is not None)
                   or (key.lower()=='secrets' and item not in (None,{})) or _secrets(item) for key,item in value.items())
    return isinstance(value,list) and any(_secrets(item) for item in value)

def validated_operation(args, *, apply_changes):
    from ... import accounts
    accounts.ensure_member()
    operation=registry().get(args.operation)
    if operation is None:raise ValueError('Unknown app operation')
    if operation.admin:accounts.require_admin()
    if operation.cluster_only:
        from ...cluster.context import enabled
        if not enabled():
            raise HTTPException(409, 'This operation requires cluster mode.')
    if (operation.write or operation.requires_apply) and not apply_changes:raise HTTPException(403,'Requested app changes are disabled.')
    if _secrets(args.arguments):raise ValueError('Enter credentials in the settings UI, never through agent tools.')
    return operation, operation.model.model_validate(args.arguments)


def execute(args, *, apply_changes):
    from ... import agent_runs
    operation, value = validated_operation(args, apply_changes=apply_changes)
    # Service endpoints return public settings/asset metadata; never serialize responses/credentials.
    from starlette.responses import Response
    durable_write=operation.write and agent_runs.ACTIVE.get() is not None
    if durable_write:agent_runs.begin_app_operation()
    try:
        result=operation.call(value)
        if isinstance(result,BaseModel):result=result.model_dump(mode='json')
        if isinstance(result,Response):
            if result.status_code>=300:raise HTTPException(result.status_code if result.status_code>=400 else 502,'The app operation did not succeed.')
            import json
            result=json.loads(result.body) if result.body else None
    except HTTPException as error:
        if durable_write:
            if error.status_code<500 or (error.headers or {}).get('X-Prism-Error-Code')=='queue_capacity':
                agent_runs.reject_app_operation()
            else:
                raise AppOperationUncertain() from error
        raise
    except Exception as error:
        if durable_write:raise AppOperationUncertain() from error
        raise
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
    if args.settings in ADMIN_SETTINGS:accounts.require_admin()
    if args.dialog:
        accounts.require_admin()
        if args.dialog=='delete_dataset' and not args.dataset_id:raise ValueError('Dataset required for deletion preview')
        if args.dialog=='delete_dashboard' and not args.board_id:raise ValueError('Dashboard required for deletion preview')
    if args.analysis_guidance is not None or args.analysis_method:
        analysis_handoff(args)
    elif args.dataset_id:
        storage.get(args.dataset_id)
    if args.board_id and not any(board['id']==args.board_id for board in get_dashboards()):raise HTTPException(404,'Dashboard unavailable.')
    return {'type':'app_action','title':args.title,'reason':'Requested application navigation','dataset_id':args.dataset_id, 'charts':[], 'execution':'apply','app_action':args.model_dump()}
