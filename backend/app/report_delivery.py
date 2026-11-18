"""Workspace SMTP, owner-scoped schedules and conservative durable delivery state."""
import json
import os
import re
import smtplib
import ssl
from datetime import datetime,timedelta,timezone
from email.message import EmailMessage
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo
from cryptography.fernet import Fernet,InvalidToken
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,field_validator
from . import accounts,assets,activity,jobs
from .localization import Language
from .cluster.context import identity,scope,enabled

router=APIRouter(prefix='/api',tags=['scheduled-reports'])
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_smtp (
 workspace TEXT PRIMARY KEY,settings TEXT NOT NULL,credential TEXT NOT NULL,revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS prism_report_schedules (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,owner TEXT NOT NULL,board_id TEXT NOT NULL,
 settings TEXT NOT NULL,next_due_at TEXT NOT NULL,revision INTEGER NOT NULL,enabled INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS prism_report_schedule_due ON prism_report_schedules(enabled,next_due_at);
CREATE TABLE IF NOT EXISTS prism_report_deliveries (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,owner TEXT NOT NULL,schedule_id TEXT NOT NULL,
 board_id TEXT NOT NULL,settings TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,error TEXT,job_id TEXT);
CREATE INDEX IF NOT EXISTS prism_report_delivery_workspace ON prism_report_deliveries(workspace,created_at);
'''
def migrate(conn):conn.execute(SCHEMA)
def execute(conn,sql,args=()):return accounts.execute(conn,sql,args)
def address(value):
    if not re.fullmatch(r'[^\s<>@,;\r\n]{1,64}@[^\s<>@,;\r\n]{1,190}\.[^\s<>@,;\r\n]{2,63}',value):raise ValueError('메일 주소를 확인하세요.')
    return value
class SMTPSettings(BaseModel):
    model_config=ConfigDict(extra='forbid')
    host:str=Field(min_length=1,max_length=253,pattern=r'^[a-zA-Z0-9.-]+$')
    port:int=Field(default=587,ge=1,le=65535)
    security:Literal['starttls','ssl','plain']='starttls'
    username:str=Field(default='',max_length=200)
    password:str|None=Field(default=None,max_length=4096,repr=False)
    sender:str=Field(max_length=254)
    timeout_seconds:int=Field(default=60,ge=1,le=600)
    revision:int=Field(default=0,ge=0)
    @field_validator('sender')
    @classmethod
    def valid_sender(cls,value):return address(value)
class Schedule(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=120,pattern=r'^[^\r\n]+$')
    board_id:str=Field(min_length=1,max_length=200)
    recipients:list[str]=Field(min_length=1,max_length=20)
    frequency:Literal['interval','daily']='daily'
    interval_minutes:int=Field(default=1440,ge=5,le=10080)
    time_of_day:str=Field(default='09:00',pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    timezone:str='UTC'  # API callers without browser context use UTC; UI sends the resolved zone.
    language:Language|None=None
    theme:Literal['light','dark']='light'
    enabled:bool=True
    revision:int|None=None
    @field_validator('recipients')
    @classmethod
    def valid_recipients(cls,values):return list(dict.fromkeys(address(v.strip()) for v in values))
    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls,value):
        from .localization import validate_timezone
        return validate_timezone(value,inherit=False)

def cipher():
    try:return Fernet(os.environ['PRISM_SMTP_ENCRYPTION_KEY'].encode())
    except (KeyError,ValueError):raise HTTPException(503,'SMTP 비밀번호 저장용 암호화 키를 운영 설정에 등록하세요.') from None

def smtp_public(row):return {**json.loads(row['settings']),'password_set':bool(row['credential']),'revision':row['revision']}
@router.get('/admin/smtp')
def get_smtp():
    accounts.require_admin()
    with accounts.connection() as conn:row=execute(conn,'SELECT * FROM prism_smtp WHERE workspace=?',(identity().workspace,)).fetchone()
    return smtp_public(row) if row else None
@router.put('/admin/smtp')
def put_smtp(spec:SMTPSettings):
    accounts.require_admin()
    if spec.security=='plain' and os.environ.get('PRISM_SMTP_ALLOW_PLAINTEXT')!='1':raise HTTPException(422,'SMTP는 STARTTLS 또는 TLS 연결을 사용하세요.')
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn)
        old=execute(conn,'SELECT * FROM prism_smtp WHERE workspace=?',(identity().workspace,)).fetchone()
        if spec.revision!=(old['revision'] if old else 0):raise HTTPException(409,'SMTP 설정이 변경되었습니다. 새로고침하세요.')
        if old and old['credential'] and spec.password is None:
            previous=json.loads(old['settings'])
            old_identity=(previous['host'].lower(),previous['port'],previous['security'],previous.get('username',''))
            new_identity=(spec.host.lower(),spec.port,spec.security,spec.username)
            if old_identity!=new_identity:
                raise HTTPException(422,'Changing the SMTP server or account requires entering the password again.')
        credential=(old['credential'] if old else '') if spec.password is None else cipher().encrypt(spec.password.encode()).decode() if spec.password else ''
        settings=spec.model_dump(exclude={'password','revision'})
        execute(conn,'INSERT INTO prism_smtp VALUES (?,?,?,?) ON CONFLICT(workspace) DO UPDATE SET settings=excluded.settings,credential=excluded.credential,revision=excluded.revision',(identity().workspace,json.dumps(settings),credential,spec.revision+1))
        accounts.audit(conn,identity().subject,'smtp.update',{'fields':['connection','sender','credential']})
        return {**settings,'password_set':bool(credential),'revision':spec.revision+1}

def next_due(spec,instant=None):
    instant=instant or activity.now()
    if spec['frequency']=='interval':return (instant+timedelta(minutes=spec['interval_minutes'])).isoformat()
    local=instant.astimezone(ZoneInfo(spec['timezone']));hour,minute=map(int,spec['time_of_day'].split(':'))
    candidate=local.replace(hour=hour,minute=minute,second=0,microsecond=0,fold=0)
    if candidate.astimezone(timezone.utc)<=instant:candidate+=timedelta(days=1)
    return candidate.astimezone(timezone.utc).isoformat()

def schedule_public(row):return {**json.loads(row['settings']),'id':row['id'],'owner':row['owner'],'next_due_at':row['next_due_at'],'revision':row['revision'],'enabled':bool(row['enabled'])}
def own(conn,identifier):
    row=execute(conn,'SELECT * FROM prism_report_schedules WHERE workspace=? AND id=?',(identity().workspace,identifier)).fetchone()
    if not row or row['owner']!=identity().subject:raise HTTPException(404,'내 보고서 예약을 찾을 수 없습니다.')
    return row
@router.get('/report-schedules')
def schedules(all_users:bool=False,search:str=''):
    if len(search)>200:raise HTTPException(422,'Schedule search is too long.')
    if all_users:accounts.require_admin()
    with accounts.connection() as conn:
        where='workspace=?' if all_users else 'workspace=? AND owner=?'
        args=(identity().workspace,) if all_users else (identity().workspace,identity().subject)
        rows=execute(conn,'SELECT * FROM prism_report_schedules WHERE '+where+' AND lower(CAST(settings AS TEXT)) LIKE ? ORDER BY next_due_at LIMIT 200',(*args,'%'+search.strip().lower()+'%')).fetchall()
    return [schedule_public(r) for r in rows]
@router.put('/report-schedules/{identifier}')
def save_schedule(identifier:str,spec:Schedule):
    with accounts.connection(write=True) as conn:
        assets.lock(conn);assets.board(conn,spec.board_id,'edit')
        old=execute(conn,'SELECT * FROM prism_report_schedules WHERE id=?',(identifier,)).fetchone()
        if old and (old['workspace']!=identity().workspace or old['owner']!=identity().subject):raise HTTPException(404,'내 보고서 예약을 찾을 수 없습니다.')
        if spec.revision!=(old['revision'] if old else None):raise HTTPException(409,'예약이 변경되었습니다. 새로고침하세요.')
        if not old and execute(conn,'SELECT count(*) AS n FROM prism_report_schedules WHERE workspace=? AND owner=?',(identity().workspace,identity().subject)).fetchone()['n']>=200:raise HTTPException(422,'개인 예약은 200개까지 등록할 수 있습니다.')
        value=spec.model_dump(exclude={'revision'});revision=(old['revision'] if old else 0)+1
        execute(conn,'INSERT INTO prism_report_schedules VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET board_id=excluded.board_id,settings=excluded.settings,next_due_at=excluded.next_due_at,revision=excluded.revision,enabled=excluded.enabled',(identifier,identity().workspace,identity().subject,spec.board_id,json.dumps(value),next_due(value),revision,int(spec.enabled)))
        accounts.audit(conn,identifier,'report_schedule.save',{'enabled':spec.enabled})
        return schedule_public(execute(conn,'SELECT * FROM prism_report_schedules WHERE id=?',(identifier,)).fetchone())
class TransferSchedule(BaseModel):
    model_config=ConfigDict(extra='forbid')
    owner:str=Field(min_length=1,max_length=200)
    revision:int=Field(ge=1)
    recipients_confirmed:bool
    resume:bool=False


@router.post('/admin/report-schedules/{identifier}/transfer')
def transfer_schedule(identifier:str,spec:TransferSchedule):
    accounts.require_admin()
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn);assets.lock(conn)
        row=execute(conn,'SELECT * FROM prism_report_schedules WHERE workspace=? AND id=?',(identity().workspace,identifier)).fetchone()
        if not row:raise HTTPException(404,'Report schedule not found.')
        if row['revision']!=spec.revision:raise HTTPException(409,'Schedule changed. Reload before transfer.')
        if not spec.recipients_confirmed:raise HTTPException(422,'Review recipients before transferring this schedule.')
        member=execute(conn,'SELECT status FROM prism_accounts WHERE workspace=? AND subject=?',(identity().workspace,spec.owner)).fetchone()
        if not member or member['status']!='active':raise HTTPException(422,'Select an active workspace member.')
        if execute(conn,"SELECT 1 FROM prism_report_deliveries WHERE workspace=? AND schedule_id=? AND status IN ('queued','rendering','sending') LIMIT 1",(identity().workspace,identifier)).fetchone():
            raise HTTPException(409,'Wait for active report deliveries before transferring ownership.')
        with scope(spec.owner,identity().workspace):assets.board(conn,row['board_id'],'edit')
        settings=json.loads(row['settings']);settings['enabled']=spec.resume
        execute(conn,'UPDATE prism_report_schedules SET owner=?,settings=?,enabled=?,revision=revision+1,next_due_at=? WHERE workspace=? AND id=?',
                (spec.owner,json.dumps(settings),int(spec.resume),next_due(settings),identity().workspace,identifier))
        accounts.audit(conn,identifier,'report_schedule.transfer',{'previous_owner':row['owner'],'new_owner':spec.owner,'resume':spec.resume})
        return schedule_public(execute(conn,'SELECT * FROM prism_report_schedules WHERE workspace=? AND id=?',(identity().workspace,identifier)).fetchone())

@router.delete('/report-schedules/{identifier}')
def remove_schedule(identifier:str):
    with accounts.connection(write=True) as conn:
        own(conn,identifier);execute(conn,'DELETE FROM prism_report_schedules WHERE id=?',(identifier,));accounts.audit(conn,identifier,'report_schedule.delete',{})
    return {'deleted':True}
@router.get('/report-deliveries')
def deliveries(offset:int=Query(0,ge=0),all_users:bool=False):
    if all_users:accounts.require_admin()
    with accounts.connection() as conn:
        where='workspace=?';args=[identity().workspace]
        if not all_users:where+=' AND owner=?';args.append(identity().subject)
        rows=execute(conn,'SELECT id,owner,schedule_id,board_id,status,created_at,updated_at,error,job_id FROM prism_report_deliveries WHERE '+where+' ORDER BY created_at DESC LIMIT 30 OFFSET ?',(*args,offset)).fetchall()
    return [dict(r) for r in rows]

def enqueue(conn,row):
    identifier=uuid4().hex;timestamp=activity.stamp()
    execute(conn,'INSERT INTO prism_report_deliveries VALUES (?,?,?,?,?,?,?,?,?,?,?)',(identifier,row['workspace'],row['owner'],row['id'],row['board_id'],row['settings'],'queued',timestamp,timestamp,None,None))
    if enabled():
        from .cluster import repository
        job=repository.submit('report_delivery',{'delivery_id':identifier},conn=conn)
        execute(conn,'UPDATE prism_report_deliveries SET job_id=? WHERE id=?',(job['id'],identifier))
    return identifier
@router.post('/report-schedules/{identifier}/send')
def send_now(identifier:str):
    with accounts.connection(write=True) as conn:
        row=own(conn,identifier);assets.board(conn,row['board_id'],'edit')
        if execute(conn,"SELECT 1 FROM prism_report_deliveries WHERE workspace=? AND owner=? AND status IN ('queued','rendering','sending') LIMIT 1",(identity().workspace,identity().subject)).fetchone():raise HTTPException(409,'현재 발송 작업이 있습니다. 완료 후 다시 실행하세요.')
        delivery=enqueue(conn,row)
    if not enabled():start_local(delivery)
    return {'delivery_id':delivery}

def start_local(identifier):
    job=jobs.submit('report_delivery',run,identifier)
    with accounts.connection() as conn:execute(conn,'UPDATE prism_report_deliveries SET job_id=? WHERE id=?',(job['id'],identifier))

def tick():
    reconcile()
    with accounts.connection() as conn:
        rows=execute(conn,"""SELECT s.workspace,s.owner,s.id FROM prism_report_schedules s
            WHERE s.enabled=1 AND s.next_due_at<=? AND NOT EXISTS (
                SELECT 1 FROM prism_report_deliveries d WHERE d.schedule_id=s.id
                AND d.status IN ('queued','rendering','sending'))
            ORDER BY s.next_due_at LIMIT 20""",(activity.stamp(),)).fetchall()
    for item in rows:
        with scope(item['owner'],item['workspace']):
            try:
                accounts.assert_active()
                with accounts.connection(write=True) as conn:
                    row=own(conn,item['id'])
                    if not row['enabled'] or row['next_due_at']>activity.stamp():continue
                    assets.board(conn,row['board_id'],'edit')
                    if execute(conn,"SELECT 1 FROM prism_report_deliveries WHERE schedule_id=? AND status IN ('queued','rendering','sending') LIMIT 1",(row['id'],)).fetchone():continue
                    delivery=enqueue(conn,row)
                    execute(conn,'UPDATE prism_report_schedules SET next_due_at=? WHERE id=?',(next_due(json.loads(row['settings'])),row['id']))
                if not enabled():start_local(delivery)
            except HTTPException as exc:
                if exc.status_code not in {403,404,410}:continue
                # Revoked users/assets cannot keep scheduling; admin audit records the pause.
                with accounts.connection(write=True) as conn:
                    execute(conn,'UPDATE prism_report_schedules SET enabled=0 WHERE id=?',(item['id'],));accounts.audit(conn,item['id'],'report_schedule.paused',{})

def update_status(identifier,status,error=None):
    with accounts.connection() as conn:execute(conn,'UPDATE prism_report_deliveries SET status=?,error=?,updated_at=? WHERE workspace=? AND id=?',(status,error,activity.stamp(),identity().workspace,identifier))

def run(identifier):
    accounts.assert_active()
    with accounts.connection(write=True) as conn:
        row=execute(conn,'SELECT * FROM prism_report_deliveries WHERE workspace=? AND id=?',(identity().workspace,identifier)).fetchone()
        if not row or row['owner']!=identity().subject:raise HTTPException(404,'발송 작업이 없습니다.')
        if row['status']=='sent':return {'delivery_id':identifier,'status':'sent'}
        if row['status']!='queued':raise HTTPException(409,'이미 시도한 발송 작업입니다. 이력을 확인하고 새 발송을 요청하세요.')
        settings=json.loads(row['settings']);assets.lock(conn);board=assets.board(conn,row['board_id'],'edit')
        smtp=execute(conn,'SELECT * FROM prism_smtp WHERE workspace=?',(identity().workspace,)).fetchone()
        if not smtp:
            execute(conn,"UPDATE prism_report_deliveries SET status='failed',error=? WHERE id=?",('관리자의 SMTP 설정이 필요합니다.',identifier));return {'delivery_id':identifier,'status':'failed'}
        execute(conn,"UPDATE prism_report_deliveries SET status='rendering',updated_at=? WHERE id=?",(activity.stamp(),identifier))
    phase='rendering'
    try:
        from .report_capture import capture
        language=settings.get('language')
        if not language:
            profile=accounts.me();language=profile['preferences']['language']
            if language=='default':language=profile['language_policy']['language']
            if language=='system':language='en'
        image,freshness=capture(board,settings['theme'],language,settings['timezone'])
        config=json.loads(smtp['settings']);password=cipher().decrypt(smtp['credential'].encode()).decode() if smtp['credential'] else ''
        accounts.assert_active()
        with accounts.connection() as conn:assets.board(conn,row['board_id'],'edit')
        message=EmailMessage();message['Subject']=settings['name'];message['From']=config['sender'];message['To']=', '.join(settings['recipients']);message['Message-ID']=f'<{identifier}@prism-report.local>'
        from .localization import translate
        label=lambda key:translate(key,language)
        text=label('대시보드')+': '+board['name']+'\n'+label('캡처 시각 (UTC)')+': '+activity.stamp()+'\n'+label('대시보드 버전')+': '+str(board['revision'])+'\n\n'
        for item in freshness:text+=f"{item['name']} · {label('상태')} {item['status']} · {label('마지막 성공')} {item['last_success_at'] or label('없음')}\n"
        text+='\n'+label('빌드 중이거나 실패한 데이터셋은 마지막 성공 데이터를 사용합니다. 표는 현재 화면 범위를 포함합니다.')
        message.set_content(text);message.add_attachment(image,maintype='image',subtype='png',filename='dashboard.png')
        # Persist the uncertainty boundary before network delivery; never automatically resend it.
        update_status(identifier,'sending');phase='sending'
        klass=smtplib.SMTP_SSL if config['security']=='ssl' else smtplib.SMTP
        extra={'context':ssl.create_default_context()} if config['security']=='ssl' else {}
        with klass(config['host'],config['port'],timeout=config['timeout_seconds'],**extra) as client:
            if config['security']=='starttls':client.starttls(context=ssl.create_default_context())
            if config['security']=='plain' and os.environ.get('PRISM_SMTP_ALLOW_PLAINTEXT')!='1':raise ValueError('Plaintext SMTP disabled')
            if config['username']:client.login(config['username'],password)
            refused=client.send_message(message)
        status='partial' if refused else 'sent';update_status(identifier,status,'일부 수신자가 거절되었습니다. 자동 재발송하지 않습니다.' if refused else None)
        activity.safe_record('report','delivery',status)
        return {'delivery_id':identifier,'status':status}
    except Exception:
        status='unknown' if phase=='sending' else 'failed'
        update_status(identifier,status,'발송 결과를 확정할 수 없습니다. 중복 발송 방지를 위해 SMTP 이력을 확인하세요.' if status=='unknown' else '캡처 또는 SMTP 설정을 확인하세요. 메일은 발송하지 않았습니다.')
        activity.safe_record('report','delivery',status)
        return {'delivery_id':identifier,'status':status}

@router.get('/admin/data-builds')
def data_builds():
    accounts.require_admin()
    from . import managed_sources
    with managed_sources.connection(readonly=True) as conn:
        rows=execute(conn,'SELECT state FROM prism_managed_sources WHERE workspace=?',(identity().workspace,)).fetchall()
    with managed_sources.capability_scope():
        return [managed_sources.summary(json.loads(row['state']) if isinstance(row['state'],str) else row['state']) for row in rows]


def reconcile():
    """Resolve abandoned deliveries from durable worker states; never resend an uncertain send."""
    cutoff=(activity.now()-timedelta(minutes=10)).isoformat()
    with accounts.connection() as conn:
        rows=execute(conn,"SELECT id,workspace,owner,job_id,status,updated_at FROM prism_report_deliveries WHERE status IN ('queued','rendering','sending') ORDER BY updated_at LIMIT 100").fetchall()
        for row in rows:
            table='prism_jobs' if enabled() else 'jobs'
            job=execute(conn,f'SELECT status FROM {table} WHERE id=?',(row['job_id'],)).fetchone() if row['job_id'] else None
            abandoned=(not job and row['updated_at']<cutoff) or (job and job['status'] in {'failed','cancelled','succeeded'})
            if abandoned:
                status='unknown' if row['status']=='sending' else 'failed'
                execute(conn,'UPDATE prism_report_deliveries SET status=?,error=?,updated_at=? WHERE id=? AND status=?',(status,'작업이 중단되었습니다. 발송 이력을 확인한 후 다시 요청하세요.',activity.stamp(),row['id'],row['status']))


@router.post('/admin/smtp/check')
def check_smtp():
    """Check TLS/authentication without submitting recipients or message data."""
    accounts.require_admin()
    with accounts.connection() as conn:row=execute(conn,'SELECT * FROM prism_smtp WHERE workspace=?',(identity().workspace,)).fetchone()
    if not row:raise HTTPException(409,'SMTP 설정을 먼저 저장하세요.')
    config=json.loads(row['settings'])
    if config['security']=='plain' and os.environ.get('PRISM_SMTP_ALLOW_PLAINTEXT')!='1':raise HTTPException(422,'TLS 연결이 필요합니다.')
    password=cipher().decrypt(row['credential'].encode()).decode() if row['credential'] else ''
    try:
        klass=smtplib.SMTP_SSL if config['security']=='ssl' else smtplib.SMTP
        extra={'context':ssl.create_default_context()} if config['security']=='ssl' else {}
        with klass(config['host'],config['port'],timeout=config['timeout_seconds'],**extra) as client:
            if config['security']=='starttls':client.starttls(context=ssl.create_default_context())
            if config['username']:client.login(config['username'],password)
            client.noop()
    except Exception:raise HTTPException(502,'SMTP 연결·TLS·인증을 확인하지 못했습니다. 운영 설정을 확인하세요.') from None
    return {'connected':True,'message_sent':False}
