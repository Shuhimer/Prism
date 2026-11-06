"""Recoverable asset deletion and bounded metadata versions; original data stays immutable."""
import json
from datetime import timedelta
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field
from . import accounts,activity,storage
from .dataset_dependencies import source_ids
from .cluster.context import identity,enabled,scope

router=APIRouter(prefix='/api/assets',tags=['asset-lifecycle'])
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_asset_policy (
 workspace TEXT PRIMARY KEY,history_count INTEGER NOT NULL,trash_days INTEGER NOT NULL,revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS prism_asset_trash (
 workspace TEXT NOT NULL,kind TEXT NOT NULL,asset_id TEXT NOT NULL,name TEXT NOT NULL,
 deleted_at TEXT NOT NULL,actor TEXT NOT NULL,PRIMARY KEY(workspace,kind,asset_id));
CREATE TABLE IF NOT EXISTS prism_asset_versions (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,kind TEXT NOT NULL,asset_id TEXT NOT NULL,
 actor TEXT NOT NULL,created_at TEXT NOT NULL,content TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS prism_asset_versions_asset ON prism_asset_versions(workspace,kind,asset_id,created_at);
'''
LOCAL='''CREATE TABLE IF NOT EXISTS prism_local_dashboards (
 workspace TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL,widgets TEXT NOT NULL,revision INTEGER NOT NULL,
 actor TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(workspace,id));'''
def migrate(conn):conn.execute(SCHEMA)
def execute(conn,sql,args=()):return accounts.execute(conn,sql,args)
def policy(conn):
    execute(conn,'INSERT INTO prism_asset_policy VALUES (?,20,30,1) ON CONFLICT(workspace) DO NOTHING',(identity().workspace,))
    return dict(execute(conn,'SELECT * FROM prism_asset_policy WHERE workspace=?',(identity().workspace,)).fetchone())
def lock(conn):
    if enabled():conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('assets:'+identity().workspace,))
def hidden(conn,kind,identifier):return execute(conn,'SELECT 1 FROM prism_asset_trash WHERE workspace=? AND kind=? AND asset_id=?',(identity().workspace,kind,identifier)).fetchone() is not None
def visible(kind,identifier):
    with accounts.connection() as conn:
        if hidden(conn,kind,identifier):raise HTTPException(410,'휴지통에 있는 자산입니다. 먼저 복구하세요.')
def snapshot(conn,kind,identifier,content):
    p=policy(conn)
    execute(conn,'INSERT INTO prism_asset_versions VALUES (?,?,?,?,?,?,?)',(uuid4().hex,identity().workspace,kind,identifier,identity().subject,activity.stamp(),json.dumps(content,ensure_ascii=False,default=str)))
    prune(conn,kind,identifier,p['history_count'])
def prune(conn,kind,identifier,count):
    old=execute(conn,'SELECT id FROM prism_asset_versions WHERE workspace=? AND kind=? AND asset_id=? ORDER BY created_at DESC,id DESC LIMIT 10000 OFFSET ?',(identity().workspace,kind,identifier,count)).fetchall()
    if old:execute(conn,'DELETE FROM prism_asset_versions WHERE id IN ('+','.join('?' for _ in old)+')',tuple(r['id'] for r in old))
def decode(row):
    result=dict(row)
    if isinstance(result.get('widgets'),str):result['widgets']=json.loads(result['widgets'])
    return result

def board(conn,identifier,action='read',allow_deleted=False):
    if not allow_deleted and hidden(conn,'dashboard',identifier):raise HTTPException(410,'휴지통에 있는 대시보드입니다.')
    if enabled():
        from .cluster import sharing
        # Lifecycle restore may read the retained row, but still enforces original ACL.
        row,access,role=sharing._access(conn,identifier,lock=True,allow_deleted=allow_deleted)
        if role is None:raise HTTPException(404,'대시보드가 없거나 접근 권한이 없습니다.')
        if action=='owner' and role!='owner':raise HTTPException(403,'소유자만 삭제·복구할 수 있습니다.')
        if action=='edit' and role not in {'owner','editor'}:raise HTTPException(403,'편집 권한이 필요합니다.')
        return decode(row)
    row=execute(conn,'SELECT * FROM prism_local_dashboards WHERE workspace=? AND id=?',(identity().workspace,identifier)).fetchone()
    if not row:raise HTTPException(404,'대시보드가 없습니다.')
    return decode(row)

def local_boards():
    with accounts.connection() as conn:
        rows=execute(conn,"SELECT * FROM prism_local_dashboards d WHERE workspace=? AND NOT EXISTS (SELECT 1 FROM prism_asset_trash t WHERE t.workspace=d.workspace AND t.kind='dashboard' AND t.asset_id=d.id) ORDER BY updated_at",(identity().workspace,)).fetchall()
    return [{**decode(r),'role':'owner'} for r in rows]

def save_local(identifier,name,widgets,revision):
    with accounts.connection(write=True) as conn:
        from .agent import validate_saved_references
        validate_saved_references(conn,widgets)
        if hidden(conn,'dashboard',identifier):raise HTTPException(410,'휴지통에 있는 대시보드입니다.')
        old=execute(conn,'SELECT * FROM prism_local_dashboards WHERE workspace=? AND id=?',(identity().workspace,identifier)).fetchone()
        if old:
            if revision!=old['revision']:raise HTTPException(409,'대시보드가 변경되었습니다. 새로고침하세요.')
            snapshot(conn,'dashboard',identifier,decode(old))
            execute(conn,'UPDATE prism_local_dashboards SET name=?,widgets=?,revision=revision+1,actor=?,updated_at=? WHERE workspace=? AND id=?',(name,json.dumps(widgets),identity().subject,activity.stamp(),identity().workspace,identifier))
        elif revision is not None:raise HTTPException(409,'대시보드가 없습니다.')
        else:execute(conn,'INSERT INTO prism_local_dashboards VALUES (?,?,?,?,1,?,?)',(identity().workspace,identifier,name,json.dumps(widgets),identity().subject,activity.stamp()))
        return {**board(conn,identifier),'role':'owner'}

def dataset(conn,identifier):
    if enabled():row=execute(conn,'SELECT id,name,definition FROM prism_datasets WHERE workspace=? AND id=? AND published',(identity().workspace,identifier)).fetchone()
    else:row=execute(conn,'SELECT id,name,definition FROM datasets WHERE id=?',(identifier,)).fetchone()
    if not row:raise HTTPException(404,'일반 데이터셋이 없습니다. SQL 갱신 데이터셋은 갱신 설정에서 관리하세요.')
    return dict(row)

def contains(value,identifier):
    if isinstance(value,str):
        if value==identifier:return True
        if value[:1] in {'{','['}:
            try:return contains(json.loads(value),identifier)
            except ValueError:pass
    if isinstance(value,dict):return any(contains(v,identifier) for v in value.values())
    if isinstance(value,list):return any(contains(v,identifier) for v in value)
    return False

def reference_reason(conn,identifier,ignore_source=None,ignore_visual=False,ignore_inputs=False,ignore_models=False):
    """Conservative: retained histories/trashed boards and model/source state also protect data."""
    tables={r['tablename'] for r in conn.execute('SELECT tablename FROM pg_tables WHERE schemaname=current_schema()').fetchall()} if enabled() else {r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    dataset_table='prism_datasets' if enabled() else 'datasets'
    conditions='workspace=? AND id<>?' if enabled() else 'id<>?';args=(identity().workspace,identifier) if enabled() else (identifier,)
    if not ignore_inputs and any(identifier in source_ids(r['definition']) for r in execute(conn,f'SELECT definition FROM {dataset_table} WHERE '+conditions,args).fetchall()):return 'dataset_reference'
    for table,column in [('prism_dashboards' if enabled() else 'prism_local_dashboards','widgets'),('prism_managed_sources','state'),('prism_models' if enabled() else 'models','artifact')]:
        if ignore_models and table in {'models','prism_models'}:continue
        if table in tables and not (ignore_visual and table in {'prism_dashboards','prism_local_dashboards'}):
            for r in execute(conn,f'SELECT {column} FROM {table}'+('' if table=='models' else ' WHERE workspace=?'),() if table=='models' else (identity().workspace,)).fetchall():
                value=json.loads(r[column]) if isinstance(r[column],str) else r[column]
                if table=='prism_managed_sources':
                    if value['id']==ignore_source:continue
                    value={k:value.get(k) for k in ['current_version_id','versions']}
                if contains(value,identifier):return 'managed_version' if table=='prism_managed_sources' else 'model_reference' if table in {'models','prism_models'} else 'dashboard_reference'
    if not ignore_inputs and 'prism_metric_versions' in tables:
        for row in execute(conn,'SELECT definition FROM prism_metric_versions WHERE workspace=?',(identity().workspace,)).fetchall():
            value=json.loads(row['definition'])
            # Explicitly trashed sources may expire normally; retaining a broken
            # metric definition must not defeat the user's cascading deletion.
            if hidden(conn,'dataset',value['dataset_id']) or hidden(conn,'managed_source',value['dataset_id']):continue
            if identifier==value.get('dataset_id') or identifier==value.get('physical_version_id') or identifier in value.get('dataset_pins',{}).values():return 'metric_reference'
    histories=execute(conn,"SELECT kind,content FROM prism_asset_versions WHERE workspace=? AND NOT(kind='dataset' AND asset_id=?) AND asset_id<>?"+(" AND kind<>'dashboard'" if ignore_visual else ""),(identity().workspace,identifier,ignore_source or '')).fetchall()
    for row in histories:
        content=json.loads(row['content']) if isinstance(row['content'],str) else row['content']
        if row['kind']=='dataset':
            if not ignore_inputs and identifier in source_ids(content.get('definition',{})):return 'dataset_history'
        elif contains(content,identifier):return 'retained_history'
    if enabled():
        active=execute(conn,"SELECT kind,payload FROM prism_jobs WHERE workspace=? AND status IN ('queued','running')",(identity().workspace,)).fetchall()
    else:
        active=execute(conn,"SELECT j.kind,p.pins AS payload FROM jobs j LEFT JOIN job_dataset_pins p ON p.job_id=j.id WHERE j.status IN ('queued','running')").fetchall()
    for job in active:
        payload=job['payload']
        if isinstance(payload,str):payload=json.loads(payload)
        if contains(payload,identifier):return 'active_job'
        # Only skip jobs with explicit dataset scope. Legacy/unscoped work stays protected.
        scoped_kinds={'analysis','pivot','prepare','prepare_preview','join','predict','agent_prompts'}
        def scoped(value):
            if not isinstance(value,dict):return False
            return any((key in {'identifier','dataset_id','datasetId','left_id','right_id'} and isinstance(item,str) and bool(item)) or scoped(item) or (isinstance(item,list) and any(scoped(v) for v in item)) for key,item in value.items())
        if job['kind'] not in scoped_kinds or not scoped(payload):return 'unscoped_active_job'
    return None


def references(conn,identifier,ignore_source=None,ignore_visual=False,ignore_inputs=False):
    return reference_reason(conn,identifier,ignore_source,ignore_visual,ignore_inputs) is not None

class Policy(BaseModel):
    model_config=ConfigDict(extra='forbid')
    history_count:int=Field(ge=1,le=200)
    trash_days:int=Field(ge=1,le=3650)
    revision:int=Field(ge=1)
class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int|None=None
class DeleteSpec(Revision):
    cascade_descendants:bool=False
    detach_references:bool=False
    reference_token:str|None=Field(default=None,max_length=64)
class Rename(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=120)
    expected_name:str

@router.get('/policy')
def get_policy():
    accounts.ensure_member()
    with accounts.connection() as conn:return policy(conn)
@router.patch('/policy')
def update_policy(spec:Policy):
    accounts.require_admin()
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn);lock(conn);old=policy(conn)
        if old['revision']!=spec.revision:raise HTTPException(409,'보존 정책이 변경되었습니다. 새로고침하세요.')
        execute(conn,'UPDATE prism_asset_policy SET history_count=?,trash_days=?,revision=revision+1 WHERE workspace=?',(spec.history_count,spec.trash_days,identity().workspace))
        for row in execute(conn,'SELECT DISTINCT kind,asset_id FROM prism_asset_versions WHERE workspace=?',(identity().workspace,)).fetchall():prune(conn,row['kind'],row['asset_id'],spec.history_count)
        accounts.audit(conn,identity().subject,'asset_policy.update',spec.model_dump())
        return policy(conn)
@router.get('/trash')
def trash(offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100),mine:bool=False):
    if not mine:accounts.require_admin()
    else:accounts.ensure_member()
    with accounts.connection() as conn:
        rows=execute(conn,'SELECT * FROM prism_asset_trash WHERE workspace=?'+(" AND kind='dashboard' AND actor=?" if mine else '')+' ORDER BY deleted_at DESC LIMIT ? OFFSET ?',((identity().workspace,identity().subject,limit,offset) if mine else (identity().workspace,limit,offset))).fetchall()
        result=[]
        for row in rows:
            if row['kind']=='dashboard':
                try:board(conn,row['asset_id'],allow_deleted=True)
                except HTTPException:continue
            result.append(dict(row))
        return result
@router.get('/{kind}/{identifier}/history')
def history(kind:Literal['dashboard','dataset','managed_source'],identifier:str):
    with accounts.connection() as conn:
        if kind=='dashboard':board(conn,identifier,allow_deleted=True)
        elif kind=='managed_source':source(conn,identifier)
        else:accounts.require_admin();dataset(conn,identifier)
        return [dict(r) for r in execute(conn,'SELECT id,actor,created_at FROM prism_asset_versions WHERE workspace=? AND kind=? AND asset_id=? ORDER BY created_at DESC,id DESC',(identity().workspace,kind,identifier)).fetchall()]
@router.get('/{kind}/{identifier}/deletion-preview')
def deletion_preview(kind:Literal['dataset','managed_source'],identifier:str,cascade:bool=False):
    from .dataset_deletion import plan
    with accounts.connection(write=True) as conn:
        lock(conn)
        return plan(conn,kind,identifier,cascade)[0]

@router.delete('/{kind}/{identifier}')
def delete(kind:Literal['dashboard','dataset','managed_source'],identifier:str,spec:DeleteSpec):
    spec=DeleteSpec.model_validate(spec.model_dump())
    with accounts.connection(write=True) as conn:
        lock(conn)
        deleted_ids=[]
        if spec.detach_references or spec.cascade_descendants:
            if kind=='dashboard':raise HTTPException(422,'데이터셋 삭제에서만 참조 해제를 사용할 수 있습니다.')
            from .dataset_deletion import detach, trash_descendants
            summary=detach(conn,kind,identifier,spec.reference_token,spec.cascade_descendants)
            if spec.cascade_descendants: deleted_ids=trash_descendants(conn,summary,identifier)
        if kind=='dashboard':
            current=board(conn,identifier,'owner')
            if spec.revision!=current['revision']:raise HTTPException(409,'대시보드가 변경되었습니다. 새로고침하세요.')
        elif kind=='managed_source':
            current=source(conn,identifier)
            if current.get('active_job') or references(conn,identifier,identifier,ignore_inputs=spec.detach_references or spec.cascade_descendants):raise HTTPException(409,'빌드 중이거나 다른 자산에서 참조하는 SQL 데이터셋입니다.')
            versions=execute(conn,'SELECT version_id FROM prism_managed_versions WHERE workspace=? AND source_id=?',(identity().workspace,identifier)).fetchall()
            if any(references(conn,r['version_id'],identifier,ignore_inputs=spec.detach_references or spec.cascade_descendants) for r in versions):raise HTTPException(409,'다른 자산이 SQL 데이터셋의 이전 버전을 참조합니다.')
        else:
            accounts.require_admin_in(conn);current=dataset(conn,identifier)
            if references(conn,identifier,ignore_inputs=spec.detach_references or spec.cascade_descendants):raise HTTPException(409,'다른 자산·보관 이력에서 참조하거나 실행 중인 작업이 있어 삭제할 수 없습니다.')
        if hidden(conn,kind,identifier):raise HTTPException(409,'이미 휴지통에 있습니다.')
        snapshot(conn,kind,identifier,current)
        execute(conn,'INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',(identity().workspace,kind,identifier,current['name'],activity.stamp(),identity().subject))
        accounts.audit(conn,identifier,'asset.delete',{'kind':kind})
    return {'deleted':True,'recoverable':True,'deleted_ids':[identifier,*deleted_ids]}
@router.post('/{kind}/{identifier}/restore')
def restore_deleted(kind:Literal['dashboard','dataset','managed_source'],identifier:str):
    with accounts.connection(write=True) as conn:
        lock(conn)
        if kind=='dashboard':board(conn,identifier,'owner',allow_deleted=True)
        elif kind=='managed_source':source(conn,identifier)
        else:accounts.require_admin_in(conn);dataset(conn,identifier)
        if not hidden(conn,kind,identifier):raise HTTPException(409,'휴지통에 없는 자산입니다.')
        execute(conn,'DELETE FROM prism_asset_trash WHERE workspace=? AND kind=? AND asset_id=?',(identity().workspace,kind,identifier))
        accounts.audit(conn,identifier,'asset.restore',{'kind':kind})
    return {'restored':True}
@router.patch('/dataset/{identifier}')
def rename(identifier:str,spec:Rename):
    accounts.require_admin()
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn);lock(conn);current=dataset(conn,identifier)
        if hidden(conn,'dataset',identifier):raise HTTPException(410,'휴지통에서 먼저 복구하세요.')
        if current['name']!=spec.expected_name:raise HTTPException(409,'데이터셋 이름이 변경되었습니다. 새로고침하세요.')
        snapshot(conn,'dataset',identifier,current)
        if enabled():execute(conn,'UPDATE prism_datasets SET name=? WHERE workspace=? AND id=?',(spec.name,identity().workspace,identifier))
        else:execute(conn,'UPDATE datasets SET name=? WHERE id=?',(spec.name,identifier))
    return {'name':spec.name}
@router.post('/{kind}/{identifier}/history/{version_id}/restore')
def restore_version(kind:Literal['dashboard','dataset','managed_source'],identifier:str,version_id:str,spec:Revision):
    with accounts.connection() as conn:
        if kind=='dashboard':current=board(conn,identifier,'edit')
        elif kind=='managed_source':current=source(conn,identifier)
        else:accounts.require_admin();current=dataset(conn,identifier)
        row=execute(conn,'SELECT content FROM prism_asset_versions WHERE workspace=? AND kind=? AND asset_id=? AND id=?',(identity().workspace,kind,identifier,version_id)).fetchone()
        if not row:raise HTTPException(404,'보존 중인 변경 이력이 없습니다.')
        content=json.loads(row['content'])
    if kind=='dashboard':
        from .features.dashboards.service import put_dashboard
        from .features.dashboards.schemas import BoardBody
        return put_dashboard(identifier,BoardBody(name=content['name'],widgets=content['widgets'],revision=spec.revision))
    if kind=='managed_source':return restore_source_version(identifier,content)
    return rename(identifier,Rename(name=content['name'],expected_name=current['name']))

def collect(limit=100):
    with accounts.connection(write=True) as conn:
        lock(conn);p=policy(conn);cutoff=(activity.now()-timedelta(days=p['trash_days'])).isoformat()
        rows=activity.retention_page(conn,'asset_trash',
            "SELECT *,deleted_at AS retention_stamp,kind||':'||asset_id AS retention_key FROM prism_asset_trash WHERE workspace=? AND deleted_at<?",
            (identity().workspace,cutoff),limit,True);deleted=[];blocked=[]
        for row in rows:
            kind= row['kind'];identifier=row['asset_id']
            if kind=='managed_source':
                if not purge_source(conn,identifier):blocked.append(identifier);continue
                table=None
            elif kind=='dataset' and references(conn,identifier):blocked.append(identifier);continue
            table=None if kind=='managed_source' else (('prism_dashboards' if enabled() else 'prism_local_dashboards') if kind=='dashboard' else ('prism_datasets' if enabled() else 'datasets'))
            if table=='datasets':execute(conn,'DELETE FROM datasets WHERE id=?',(identifier,))
            elif table:execute(conn,f'DELETE FROM {table} WHERE workspace=? AND id=?',(identity().workspace,identifier))
            execute(conn,'DELETE FROM prism_asset_versions WHERE workspace=? AND kind=? AND asset_id=?',(identity().workspace,kind,identifier))
            execute(conn,'DELETE FROM prism_asset_trash WHERE workspace=? AND kind=? AND asset_id=?',(identity().workspace,kind,identifier));deleted.append(identifier)
        names={r['tablename'] for r in conn.execute('SELECT tablename FROM pg_tables WHERE schemaname=current_schema()').fetchall()} if enabled() else {r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if 'prism_managed_sources' in names:prune_source_versions(conn)
        return {'deleted':deleted,'blocked':blocked}


def source(conn,identifier):
    from . import managed_sources
    state=managed_sources.read(conn,identifier)
    managed_sources.authorize(state,True)
    return state

def restore_source_version(identifier,content):
    from . import managed_sources
    with accounts.connection(write=True) as conn:
        lock(conn);state=source(conn,identifier)
        if hidden(conn,'managed_source',identifier):raise HTTPException(410,'휴지통에서 먼저 복구하세요.')
        if state['active_job']:raise HTTPException(409,'빌드 완료 후 이전 버전을 복구하세요.')
        version=content.get('version_id') or content.get('current_version_id')
        if not version:raise HTTPException(409,'성공한 데이터가 없는 버전입니다.')
        dataset(conn,version)
        snapshot(conn,'managed_source',identifier,{'name':state['name'],'version_id':state['current_version_id'],'last_success_at':state['last_success_at'],'incremental_state':state.get('incremental_state')})
        state['current_version_id']=version;state['last_success_at']=content.get('last_success_at');state['status']='succeeded';state['freshness']='stale'
        if state.get('incremental'):state['incremental_state']=content.get('incremental_state')
        managed_sources.write(conn,state);accounts.audit(conn,identifier,'asset.restore_version',{'kind':'managed_source'})
    return {'restored':True,'version_id':version}

def purge_source(conn,identifier):
    from . import managed_sources
    state=managed_sources.read(conn,identifier)
    versions=execute(conn,'SELECT version_id FROM prism_managed_versions WHERE workspace=? AND source_id=?',(identity().workspace,identifier)).fetchall()
    if state['active_job'] or references(conn,identifier,identifier) or any(references(conn,r['version_id'],identifier) for r in versions):return False
    for row in versions:delete_physical(conn,row['version_id'])
    execute(conn,'DELETE FROM prism_managed_versions WHERE workspace=? AND source_id=?',(identity().workspace,identifier))
    execute(conn,'DELETE FROM prism_managed_sources WHERE workspace=? AND id=?',(identity().workspace,identifier))
    return True

def delete_physical(conn,identifier):
    if enabled():execute(conn,'DELETE FROM prism_datasets WHERE workspace=? AND id=?',(identity().workspace,identifier))
    else:execute(conn,'DELETE FROM datasets WHERE id=?',(identifier,))

def prune_source_versions(conn):
    from . import managed_sources
    from .features.datasets.run_references import retained_dataset_ids
    run_versions=retained_dataset_ids(conn)
    p=policy(conn);cutoff=(activity.now()-timedelta(days=p['trash_days'])).isoformat()
    for row in execute(conn,'SELECT state FROM prism_managed_sources WHERE workspace=?',(identity().workspace,)).fetchall():
        state=json.loads(row['state']) if isinstance(row['state'],str) else row['state']
        if state['active_job']:continue
        state['versions']=state['versions'][:p['history_count']+1]
        managed_sources.write(conn,state)
        kept={v['version_id'] for v in state['versions']}|{state['current_version_id']}
        table='prism_datasets' if enabled() else 'datasets'
        rows=execute(conn,f'SELECT d.id FROM {table} d JOIN prism_managed_versions v ON v.version_id=d.id WHERE v.workspace=? AND v.source_id=? AND d.created_at<? LIMIT 100',(identity().workspace,state['id'],cutoff)).fetchall()
        for version in rows:
            if version['id'] in kept or version['id'] in run_versions or references(conn,version['id'],state['id']):continue
            delete_physical(conn,version['id']);execute(conn,'DELETE FROM prism_managed_versions WHERE workspace=? AND version_id=?',(identity().workspace,version['id']))


def collect_local_files(limit=100):
    """Only aged service-owned immutable files; never external input paths."""
    import re
    if enabled():return []
    root=storage.catalog_path().parent.resolve();folder=root/'files';removed=[]
    with accounts.connection(write=True) as conn:
        if execute(conn,"SELECT 1 FROM jobs WHERE status IN ('queued','running') LIMIT 1").fetchone():return []
        names={r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        values=[]
        for table,column in [('datasets','definition'),('prism_asset_versions','content'),('models','artifact')]:
            if table in names:values.extend(r[column] for r in conn.execute(f'SELECT {column} FROM {table}'))
        cutoff=(activity.now()-timedelta(days=1)).timestamp()
        for path in folder.glob('*.parquet'):
            if len(removed)>=limit:break
            if not re.fullmatch(r'[a-f0-9]{32}\.parquet',path.name) or path.is_symlink() or path.stat().st_mtime>=cutoff:continue
            relative=str(path.relative_to(root))
            if any(contains(value,relative) or contains(value,str(path)) for value in values):continue
            path.unlink();removed.append(relative)
    return removed
