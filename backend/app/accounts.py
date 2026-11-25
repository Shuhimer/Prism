"""Workspace membership and preferences layered on verified external identities."""
from contextlib import contextmanager
from datetime import datetime,timezone
from typing import Literal
from uuid import uuid4
import json
import os
import sqlite3
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,field_validator
from .infrastructure.persistence.sqlite import ensure_schema
from . import storage
from .localization import UserLanguage
from .cluster.context import enabled,identity

router=APIRouter(prefix='/api',tags=['accounts'])
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_accounts (
 workspace TEXT NOT NULL,subject TEXT NOT NULL,display_name TEXT NOT NULL,
 preferences TEXT NOT NULL,role TEXT NOT NULL,status TEXT NOT NULL,revision INTEGER NOT NULL,
 created_at TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(workspace,subject));
CREATE TABLE IF NOT EXISTS prism_account_audit (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,actor TEXT NOT NULL,target TEXT NOT NULL,
 action TEXT NOT NULL,detail TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS prism_account_audit_workspace ON prism_account_audit(workspace,created_at);
'''

def migrate(conn):conn.execute(SCHEMA)
def now():return datetime.now(timezone.utc).isoformat()
def execute(conn,sql,args=()):return conn.execute(sql.replace('?','%s') if enabled() else sql,args)

@contextmanager
def connection(write=False,resource=None):
    if enabled():
        from .cluster import db
        with db.connection() as conn:
            if write:
                gate='accounts:'+identity().workspace
                if resource:
                    conn.execute('SELECT pg_advisory_xact_lock_shared(hashtextextended(%s,0))',(gate,))
                    conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(gate+':'+resource,))
                else:conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(gate,))
            yield conn
    else:
        with storage.connect() as conn:
            from . import activity,assets,report_delivery,localization,dataset_context,ai_usage
            from .features.relationships import service as relationships
            conn.row_factory=sqlite3.Row
            ensure_schema(conn, 'accounts-retention-cursors-v1', SCHEMA+activity.SCHEMA+assets.SCHEMA+assets.LOCAL+report_delivery.SCHEMA+localization.SCHEMA+dataset_context.SCHEMA+ai_usage.SCHEMA+relationships.SCHEMA)
            if write:conn.execute('BEGIN IMMEDIATE')
            yield conn

class Preferences(BaseModel):
    model_config=ConfigDict(extra='forbid')
    language:UserLanguage='default'
    theme:Literal['system','light','dark']='system'
    timezone:str=Field(default='default',max_length=100)
    default_page:Literal['management','data','modeler','relationships','builder','dashboard','statistics','mining']='management'
    navigation_position:Literal['left','top']='top'
    show_library:bool=True
    auto_recommend:bool=False
    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls,value):
        from .localization import validate_timezone
        return validate_timezone(value)


class ProfileUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    display_name:str=Field(min_length=1,max_length=80)
    preferences:Preferences
    revision:int=Field(ge=1)
    @field_validator('display_name')
    @classmethod
    def nonempty(cls,value):
        if not value.strip():raise ValueError('표시 이름을 입력하세요.')
        return value.strip()

class MemberCreate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    subject:str=Field(min_length=1,max_length=200)
    display_name:str=Field(min_length=1,max_length=80)
    role:Literal['admin','member']='member'
    @field_validator('subject','display_name')
    @classmethod
    def nonempty(cls,value):
        if value!=value.strip() or not value:raise ValueError('앞뒤 공백 없이 입력하세요.')
        return value

class MemberUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    role:Literal['admin','member']
    status:Literal['active','suspended']
    revision:int=Field(ge=1)


def bootstrap(subject=None):
    who=identity()
    if not enabled():return (subject or who.subject)=='local'
    try:
        mapping=json.loads(os.environ.get('PRISM_WORKSPACE_ADMINS','{}'))
        values=mapping.get(who.workspace,[]) if isinstance(mapping,dict) else []
        return isinstance(values,list) and (subject or who.subject) in values
    except (ValueError,TypeError):return False


def row(conn,subject=None):
    return execute(conn,'SELECT * FROM prism_accounts WHERE workspace=? AND subject=?',(identity().workspace,subject or identity().subject)).fetchone()

def audit(conn,target,action,detail):
    execute(conn,'INSERT INTO prism_account_audit VALUES (?,?,?,?,?,?,?)',(uuid4().hex,identity().workspace,identity().subject,target,action,json.dumps(detail,ensure_ascii=False),now()))

def public(item):
    return {**{k:item[k] for k in ('subject','display_name','role','status','revision','created_at','updated_at')},'preferences':Preferences(**json.loads(item['preferences'])).model_dump(),'bootstrap_admin':bootstrap(item['subject'])}


def ensure_member():
    with connection() as conn:member=row(conn)
    if member is None or (bootstrap() and member['role']!='admin'):
        with connection(write=True) as conn:
            member=row(conn)
            if member is None:
                timestamp=now()
                execute(conn,'INSERT INTO prism_accounts VALUES (?,?,?,?,?,?,?,?,?)',(identity().workspace,identity().subject,'로컬 사용자' if not enabled() else identity().subject[:80],Preferences().model_dump_json(),'admin' if bootstrap() else 'member','active',1,timestamp,timestamp))
                audit(conn,identity().subject,'account.register',{'bootstrap_admin':bootstrap()})
            elif bootstrap() and member['role']!='admin':
                execute(conn,"UPDATE prism_accounts SET role='admin',revision=revision+1,updated_at=? WHERE workspace=? AND subject=?",(now(),identity().workspace,identity().subject))
                audit(conn,identity().subject,'account.bootstrap',{})
            member=row(conn)
    if member['status']!='active':raise HTTPException(403,'이 워크스페이스에서 이용이 중지된 계정입니다. 관리자에게 문의하세요.')
    return member


def assert_active(conn=None):
    if conn is None:return ensure_member()
    member=row(conn)
    if member and member['status']!='active':raise HTTPException(403,'이용이 중지된 계정의 작업은 게시할 수 없습니다.')


def is_admin():
    return ensure_member()['role']=='admin'

def require_admin_in(conn):
    member=row(conn)
    if not member or member['status']!='active' or member['role']!='admin':raise HTTPException(403,'워크스페이스 관리자 권한이 필요합니다.')

def require_admin():
    if not is_admin():raise HTTPException(403,'워크스페이스 관리자 권한이 필요합니다.')


def workspace_name():
    if enabled(): return identity().workspace
    from .workspaces import local_entries
    return next((entry['name'] for entry in local_entries() if entry['id']==identity().workspace),identity().workspace)


def _prompt_metrics():
    from .features.agent_support.prompt_rollout import metrics_enabled
    return {'prompt_metrics_enabled': True} if metrics_enabled() else {}


@router.get('/me')
def me():
    member=ensure_member()
    return {**public(member),**_prompt_metrics(),'workspace':identity().workspace,'workspace_name':workspace_name(),'mode':'cluster' if enabled() else 'local','authentication':'external' if enabled() else 'local','can_manage_accounts':member['role']=='admin','language_policy':language_policy()}


@router.patch('/me')
def update_me(spec:ProfileUpdate):
    ensure_member()
    with connection(write=True) as conn:
        member=row(conn)
        if member['status']!='active':raise HTTPException(403,'이용이 중지된 계정입니다.')
        if member['revision']!=spec.revision:raise HTTPException(409,'프로필이 다른 화면에서 변경되었습니다. 새로고침 후 다시 저장하세요.')
        execute(conn,'UPDATE prism_accounts SET display_name=?,preferences=?,revision=revision+1,updated_at=? WHERE workspace=? AND subject=?',(spec.display_name,spec.preferences.model_dump_json(),now(),identity().workspace,identity().subject))
        audit(conn,identity().subject,'profile.update',{'fields':['display_name','preferences']})
        return {**public(row(conn)),**_prompt_metrics(),'workspace':identity().workspace,'workspace_name':workspace_name(),'mode':'cluster' if enabled() else 'local','authentication':'external' if enabled() else 'local','can_manage_accounts':member['role']=='admin','language_policy':language_policy(conn)}


@router.get('/admin/accounts')
def members(search:str=Query(default='',max_length=200),offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)):
    require_admin()
    # Escape wildcards: search is literal, parameterized and workspace-scoped.
    pattern='%'+search.lower().replace('!','!!').replace('%','!%').replace('_','!_')+'%'
    where="workspace=? AND (lower(subject) LIKE ? ESCAPE '!' OR lower(display_name) LIKE ? ESCAPE '!')"
    with connection() as conn:
        rows=execute(conn,'SELECT * FROM prism_accounts WHERE '+where+' ORDER BY subject LIMIT ? OFFSET ?',(identity().workspace,pattern,pattern,limit,offset)).fetchall()
        total=execute(conn,'SELECT count(*) AS n FROM prism_accounts WHERE '+where,(identity().workspace,pattern,pattern)).fetchone()['n']
        from .activity import access_times
        seen=access_times(conn,[r['subject'] for r in rows])
    return {'accounts':[{**public(r),'last_seen_at':seen.get(r['subject'])} for r in rows],'total':total,'offset':offset,'limit':limit}


@router.post('/admin/accounts',status_code=201)
def create_member(spec:MemberCreate):
    require_admin()
    if not enabled():raise HTTPException(409,'로컬 모드는 단일 사용자입니다. 계정 관리는 인증이 구성된 서버 모드에서 사용하세요.')
    with connection(write=True) as conn:
        require_admin_in(conn)
        if row(conn,spec.subject):raise HTTPException(409,'이미 등록된 계정입니다.')
        timestamp=now()
        execute(conn,'INSERT INTO prism_accounts VALUES (?,?,?,?,?,?,?,?,?)',(identity().workspace,spec.subject,spec.display_name,Preferences().model_dump_json(),spec.role,'active',1,timestamp,timestamp))
        audit(conn,spec.subject,'account.create',{'role':spec.role})
        return public(row(conn,spec.subject))


@router.patch('/admin/accounts/{subject:path}')
def update_member(subject:str,spec:MemberUpdate):
    require_admin()
    with connection(write=True) as conn:
        require_admin_in(conn)
        member=row(conn,subject)
        if not member:raise HTTPException(404,'이 워크스페이스에 등록되지 않은 계정입니다.')
        if member['revision']!=spec.revision:raise HTTPException(409,'계정 상태가 변경되었습니다. 목록을 새로고침하세요.')
        reducing=spec.role!='admin' or spec.status!='active'
        if reducing and (subject==identity().subject or bootstrap(subject)):raise HTTPException(409,'현재 관리자 또는 초기 관리자의 권한을 낮추거나 이용을 중지할 수 없습니다.')
        if reducing and member['role']=='admin' and member['status']=='active':
            count=execute(conn,"SELECT count(*) AS n FROM prism_accounts WHERE workspace=? AND role='admin' AND status='active'",(identity().workspace,)).fetchone()['n']
            if count<=1:raise HTTPException(409,'활성 관리자 한 명 이상이 필요합니다.')
        execute(conn,'UPDATE prism_accounts SET role=?,status=?,revision=revision+1,updated_at=? WHERE workspace=? AND subject=?',(spec.role,spec.status,now(),identity().workspace,subject))
        audit(conn,subject,'account.update',{'before':{'role':member['role'],'status':member['status']},'after':{'role':spec.role,'status':spec.status}})
        return public(row(conn,subject))


@router.get('/admin/audit')
def audit_list(offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)):
    require_admin()
    with connection() as conn:
        rows=execute(conn,'SELECT * FROM prism_account_audit WHERE workspace=? ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?',(identity().workspace,limit,offset)).fetchall()
    return {'events':[{**dict(r),'detail':json.loads(r['detail'])} for r in rows],'offset':offset,'limit':limit}


@router.get('/admin/configuration')
def configuration():
    require_admin()
    from . import connectors,python_preparation
    available=connectors.catalog()
    return {'connections':[{'name':item['name'],'kind':item['kind'],'table_count':len(item.get('tables',[]))} for item in available],
            'python_enabled':python_preparation.configuration()['enabled'],
            'ai_credentials_ready':bool(os.environ.get('PRISM_AI_ENCRYPTION_KEY')),
            'authentication':'external' if enabled() else 'local',
            'connection_management':'workspace_admin','jdbc_management':'deployment'}


def language_policy(conn=None):
    from . import localization
    if conn is not None:return localization.settings(conn)
    with connection() as handle:return localization.settings(handle)
