"""Owner-scoped durable agent checkpoints over the existing job queue.

A run coordinates short agent jobs and never holds a worker while child jobs
execute. Stable job keys prevent replay from creating another child operation.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sqlite3
import time
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict, ValidationError
from . import accounts, storage, jobs
from .cluster.context import enabled, identity, scope
from .infrastructure.persistence.sqlite import ensure_schema

from .features.agent_support.run_contracts import RunView,RunList

router=APIRouter(prefix='/api/agent/runs',tags=['agent'])
ACTIVE=ContextVar('agent_run',default=None)
PHASE=ContextVar('agent_run_phase',default=None)
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_agent_runs (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,owner TEXT NOT NULL,
 request TEXT NOT NULL,reply TEXT NOT NULL,state TEXT NOT NULL,
 phase INTEGER NOT NULL,active_job TEXT,revision INTEGER NOT NULL,
 calls INTEGER NOT NULL,tokens INTEGER NOT NULL,error TEXT,
 created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS prism_agent_runs_owner ON prism_agent_runs(workspace,owner,updated_at);
'''
TERMINAL={'completed','cancelled'}
_SCAN_OFFSETS={}
_NEXT_RETENTION={}
MAX_CALLS=128
MAX_TOKENS=8000000

def migrate(conn):
    conn.execute(SCHEMA)
    conn.execute("CREATE INDEX IF NOT EXISTS prism_agent_phase_run ON prism_jobs ((payload->>'_agent_run')) WHERE kind='agent_chat'")
def now():return datetime.now(timezone.utc).isoformat()
def dump(value):return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True)

@contextmanager
def connection(write=False):
    if enabled():
        with accounts.connection(write=write) as conn:yield conn
    else:
        with storage.connect() as conn:
            conn.row_factory=sqlite3.Row
            ensure_schema(conn,'agent-runs-v1',SCHEMA+"CREATE INDEX IF NOT EXISTS agent_phase_run ON job_dataset_pins(json_extract(pins,'$._agent_run'));")
            if write:conn.execute('BEGIN IMMEDIATE')
            yield conn

def read(conn,identifier):
    who=identity()
    row=accounts.execute(conn,'SELECT * FROM prism_agent_runs WHERE id=? AND workspace=? AND owner=?',(identifier,who.workspace,who.subject)).fetchone()
    if row is None:raise HTTPException(404,'Agent task not found.')
    return {**dict(row),'request':json.loads(row['request']),'reply':json.loads(row['reply'])}

def authorize(row):
    accounts.ensure_member()
    storage.authorize_payload({'spec':row['request'],'_dataset_pins':row['request'].get('_dataset_pins',{})})
    # Structured memories may refer to sources discovered beyond the initial screen.
    from .features.agent_support.references import merge_references
    ledger=merge_references(row['request'].get('task_references'),row['reply'].get('task_references'))
    boards=None
    context = row['request'].get('context') or {}
    job_ids = set(context.get('analysis_job_ids') or [])
    if context.get('visible_analysis'):
        job_ids.add(context['visible_analysis']['job_id'])
    for ref in ledger['references']:
        if ref['kind']=='dataset':
            storage.authorize_payload({'dataset_id':ref['id'],**({'identifier':ref['version_id']} if ref.get('version_id') else {})})
        elif ref['kind']=='metric':
            from .features.metrics.service import get as get_metric
            get_metric(ref['id'],ref.get('revision'))
        elif ref['kind']=='job':job_ids.add(ref['id'])
        elif ref['kind'] in {'board','widget'}:
            board_id=ref['id'] if ref['kind']=='board' else ref.get('board_id')
            if board_id:
                if boards is None:
                    from .features.dashboards import service
                    boards={item['id'] for item in service.get_dashboards()}
                if board_id not in boards:raise HTTPException(404,'Referenced dashboard is no longer accessible.')
    # Read authorization also covers completed children, not only the original input.
    for kind in ('analysis_jobs', 'service_jobs'):
        job_ids.update(child['id'] for child in row['reply'].get(kind, []))
    for job_id in job_ids:
        jobs.get(job_id)

def get(identifier):
    with connection() as conn:row=read(conn,identifier)
    authorize(row)
    return row

def update(identifier,revision,**fields):
    fields['updated_at']=now()
    for key in ('request','reply'):
        if key in fields:fields[key]=dump(fields[key])
    with connection(write=True) as conn:
        result=accounts.execute(conn,'UPDATE prism_agent_runs SET '+','.join(k+'=?' for k in fields)+',revision=revision+1 WHERE id=? AND workspace=? AND owner=? AND revision=?',(*fields.values(),identifier,identity().workspace,identity().subject,revision))
        return bool(result.rowcount)

def public(row):
    return {k:row[k] for k in ('id','state','phase','revision','active_job','calls','tokens','error','created_at','updated_at')}|{'request':{k:v for k,v in row['request'].items() if not k.startswith('_') and k!='images'},'reply':row['reply'],'limits':limits()}

class Start(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id:str=Field(min_length=1,max_length=100,pattern=r'^[a-zA-Z0-9_-]+$')
    request:dict

@router.post('',response_model=RunView)
def start(body:Start):
    from . import agent
    accounts.ensure_member()
    try:spec=agent.ChatRequest.model_validate(body.request)
    except ValidationError:raise HTTPException(422,'Invalid agent task request.') from None
    if spec.user_answers:raise HTTPException(422,'Start a task before answering its question.')
    config=agent.require_enabled(model_id=spec.model_id,has_images=bool(spec.images),message=spec.message)
    spec=spec.model_copy(update={'model_id':config.get('id'),'continue_analysis':spec.apply_changes,'continuation_round':0})
    request=spec.model_dump()
    # Persist the UI's explicit configuration, not defaults added by validation.
    # Restoring a task must not look like an edit to an otherwise unchanged UI.
    request['context']=spec.context.model_dump(exclude_unset=True)
    request['_dataset_pins']=storage.capture_pins({'spec':request})
    request['_model_signature']=hashlib.sha256(dump([config.get('id'),config['model'],config['base_url']]).encode()).hexdigest()
    identifier=hashlib.sha256(dump([identity().workspace,identity().subject,body.request_id]).encode()).hexdigest()[:32]
    # Compare the original logical request on replay, not a newly resolved version.
    request['_original_hash']=hashlib.sha256(dump(body.request).encode()).hexdigest()
    with connection(write=True) as conn:
        existing=accounts.execute(conn,'SELECT id FROM prism_agent_runs WHERE id=?',(identifier,)).fetchone()
        if existing:
            row=read(conn,identifier)
            if row['request']['_original_hash']!=request['_original_hash']:raise HTTPException(409,'Request ID was already used for a different task.')
        else:
            stamp=now()
            accounts.execute(conn,'INSERT INTO prism_agent_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(identifier,identity().workspace,identity().subject,dump(request),'{}','queued',0,None,1,0,0,None,stamp,stamp))
    advance(identifier)
    return public(get(identifier))

def submit_once(kind,payload,key,function=None,args=()):
    """Cluster outbox idempotency; local persisted IDs fail closed after a crash."""
    identifier=hashlib.sha256((identity().workspace+':'+key).encode()).hexdigest()[:32]
    if enabled():
        from .cluster import repository,db
        try:
            existing=repository.get(identifier)
        except HTTPException as error:
            if error.status_code!=404:raise
        else:
            from .cluster.context import attempt
            if attempt():
                with db.connection() as conn:repository.guard(conn)
            return existing
        with db.connection() as conn:
            result=repository.submit(kind,payload,key,conn=conn,identifier=identifier)
            from .cluster.context import attempt
            if attempt():repository.guard(conn)
            return result
    identifier=hashlib.sha256((identity().workspace+':'+key).encode()).hexdigest()[:32]
    storage.authorize_payload(payload)
    pins=storage.capture_pins(payload)
    with storage.connect() as conn:
        exists=conn.execute('SELECT id FROM jobs WHERE id=?',(identifier,)).fetchone()
    if exists:return jobs.get(identifier)
    if not jobs.pending(kind).acquire(blocking=False):raise HTTPException(503,'Job queue is full.',headers={'Retry-After':'2','X-Prism-Error-Code':'queue_capacity'})
    slot_owned=True
    release=None
    try:
        who=identity()
        release=jobs.admission.reserve(kind,(who.workspace,who.subject))
        with storage.connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            created=not conn.execute('SELECT id FROM jobs WHERE id=?',(identifier,)).fetchone()
            if created:
                jobs.create_job(conn,identifier,kind)
                conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',(identifier,dump({**payload,'_dataset_pins':pins})))
        if created:
            jobs.start_job(identifier,kind,function,*args,slots_reserved=True,pins=pins,admission_release=release)
            slot_owned=False  # The dispatched worker now releases this slot.
    finally:
        if slot_owned:
            if release:release()
            jobs.pending(kind).release()
    return jobs.get(identifier)

def check_current():
    identifier=ACTIVE.get()
    if identifier:
        row=get(identifier)
        if row['state'] not in {'running','submitting'} or row['phase']!=PHASE.get():raise HTTPException(409,'Agent task execution is no longer current.')

def checkpoint_references(ledger, *, summary=None):
    identifier=ACTIVE.get()
    if not identifier:return
    from .features.agent_support.references import merge_references
    with connection(write=True) as conn:
        row=read(conn,identifier)
        if row['state'] not in {'running','submitting'} or row['phase']!=PHASE.get():raise HTTPException(409,'Agent task execution is no longer current.')
        references=merge_references(row['request'].get('task_references'),ledger)
        request = {**row['request'], 'task_references':references}
        if summary is not None:
            # Only a completed, bounded model summary replaces historical turns.
            # Keep the original user request, explicit answers and pinned identities.
            request.update(task_summary=summary, history=[])
        if request!=row['request']:
            accounts.execute(conn,'UPDATE prism_agent_runs SET request=?,revision=revision+1 WHERE id=?',(dump(request),identifier))

def checkpoint_pins():
    identifier=ACTIVE.get()
    pins=storage.capture_pins({})
    if not identifier:return pins
    with connection(write=True) as conn:
        row=read(conn,identifier)
        if row['state'] not in {'running','submitting'} or row['phase']!=PHASE.get():raise HTTPException(409,'Agent task execution is no longer current.')
        previous=row['request'].get('_dataset_pins',{})
        if any(key in previous and previous[key]!=value for key,value in pins.items()):raise HTTPException(409,'Task input version changed. Recheck the original data version.')
        combined={**previous,**pins}
        if combined!=previous:
            request={**row['request'],'_dataset_pins':combined}
            accounts.execute(conn,'UPDATE prism_agent_runs SET request=?,revision=revision+1 WHERE id=?',(dump(request),identifier))
    return combined

def tool_key(kind,payload):
    identifier=ACTIVE.get()
    if not identifier:return None
    row=get(identifier)
    if row['state'] not in {'running','submitting'} or row['phase']!=PHASE.get():raise HTTPException(409,'Agent task execution is no longer current.')
    storage.capture_pins(payload)
    pinned={**payload,'_dataset_pins':checkpoint_pins()}
    return 'agent-step:'+identifier+':'+hashlib.sha256(dump([kind,pinned]).encode()).hexdigest()

@contextmanager
def execution(identifier,phase):
    row=get(identifier)
    if row['state'] not in {'running','submitting'} or row['phase']!=phase:raise HTTPException(409,'Agent task execution is no longer current.')
    token=ACTIVE.set(identifier);phase_token=PHASE.set(phase)
    try:
        with storage.pin_scope({**storage.capture_pins({}),**row['request'].get('_dataset_pins',{})}):yield row
    finally:ACTIVE.reset(token);PHASE.reset(phase_token)

def limits():
    from .ai_policy import read as policy
    value=policy()
    return {'calls':value.run_max_calls,'tokens':value.run_max_tokens,'retention_days':value.run_retention_days}

def reserve(estimated_tokens):
    identifier=ACTIVE.get()
    if not identifier:return
    check_current()
    accounts.ensure_member()
    budget=limits()
    with connection(write=True) as conn:
        row=read(conn,identifier)
        if row['state'] not in {'running','submitting'} or row['phase']!=PHASE.get():raise HTTPException(409,'Agent task execution is no longer current.')
        if row['calls']>=budget['calls'] or row['tokens']+estimated_tokens>budget['tokens']:
            raise HTTPException(429,'Agent task budget exhausted. Completed results are retained.')
        accounts.execute(conn,'UPDATE prism_agent_runs SET calls=calls+1,tokens=tokens+?,updated_at=? WHERE id=?',(estimated_tokens,now(),identifier))

def reconcile_usage(reserved,usage):
    identifier=ACTIVE.get()
    used=usage.get('total_tokens') if isinstance(usage,dict) else None
    if not identifier or type(used) is not int or used<0:return
    with connection(write=True) as conn:
        accounts.execute(conn,'UPDATE prism_agent_runs SET tokens=tokens+? WHERE id=?',(used-reserved,identifier))

def merge_progress(previous,current):
    events={event['id']:event for event in [*previous,*current] if isinstance(event,dict) and isinstance(event.get('id'),str)}
    return list(events.values())[-64:]

def merge(previous,reply):
    children={item['id']:item for item in [*previous.get('analysis_jobs',[]),*reply.get('analysis_jobs',[])]}
    result={**reply,'analysis_jobs':list(children.values()),'tools':[*previous.get('tools',[]),*reply.get('tools',[])][-192:],'progress':merge_progress(previous.get('progress',[]),reply.get('progress',[]))}
    changes=list(dict.fromkeys([*previous.get('service_changes',[]),*reply.get('service_changes',[])]))
    service_jobs={item['id']:item for item in [*previous.get('service_jobs',[]),*reply.get('service_jobs',[])]}
    if changes:result['service_changes']=changes
    if service_jobs:result['service_jobs']=list(service_jobs.values())
    return result

def advance(identifier):
    from . import agent
    row=get(identifier)
    try:
        state=row['state']
        if state in {'queued','submitting'}:
            if state=='submitting' and datetime.fromisoformat(row['updated_at'])>datetime.now(timezone.utc)-timedelta(seconds=30):return
            if not update(identifier,row['revision'],state='submitting'):return
            row=get(identifier)
            spec={k:v for k,v in row['request'].items() if not k.startswith('_')}
            config=agent.require_enabled(model_id=spec.get('model_id'),has_images=bool(spec.get('images')),message=spec['message'])
            signature=hashlib.sha256(dump([config.get('id'),config['model'],config['base_url']]).encode()).hexdigest()
            if signature!=row['request']['_model_signature']:raise HTTPException(409,'Task model configuration changed. Start a new task with the required model.')
            payload={'spec':spec,'_agent_run':identifier,'_agent_phase':row['phase'],'_dataset_pins':row['request'].get('_dataset_pins',{})}
            with storage.pin_scope(payload['_dataset_pins']):
                job=submit_once('agent_chat',payload,f'agent-run:{identifier}:{row["phase"]}',agent.dispatch,('agent_chat',payload))
            latest=get(identifier)
            if latest['state']=='submitting' and latest['phase']==row['phase']:
                update(identifier,latest['revision'],state='running',active_job=job['id'],error=None)
        elif state=='running':
            job=jobs.get(row['active_job'])
            if job['status'] in {'queued','running'}:return
            if job['status']!='succeeded':
                update(identifier,row['revision'],state='paused',error=job.get('error') or 'Agent task interrupted; completed results are retained.')
                return
            if not isinstance((job.get('result') or {}).get('value'),dict):raise HTTPException(409,'Task result has expired or is unavailable. Start a new task.')
            reply=merge(row['reply'],job['result']['value'])
            reply['run_id']=identifier
            reply['execution_measurements']=[*row['reply'].get('execution_measurements',[]),{'phase':row['phase'],'job_id':job['id'],**job['result'].get('measurements',{})}][-32:]
            for index,proposal in enumerate(reply.get('proposals',[])):
                proposal['application_id']=identifier+'-'+str(row['phase'])+'-'+str(index)
            request=dict(row['request'])
            request['task_summary']=reply.get('task_summary') or request.get('task_summary','')
            request['task_references']=reply.get('task_references') or request.get('task_references')
            context=request['context']
            run_ids=[*(context.get('analysis_job_ids') or []),*(x['id'] for x in reply.get('analysis_jobs',[]))]
            visible=(context.get('visible_analysis') or {}).get('job_id')
            if visible:run_ids.append(visible)
            request['context']={**context,'analysis_job_ids':list(dict.fromkeys(reversed(run_ids)))[:32][::-1]}
            if reply.get('question'):next_state='waiting_user'
            elif reply.get('continuation'):next_state='waiting_jobs'
            else:next_state='ready' if reply.get('proposals') else 'completed'
            update(identifier,row['revision'],state=next_state,reply=reply,request=request,error=None)
        elif state=='waiting_jobs':
            if any(jobs.get(j['id'])['status'] in {'queued','running'} for j in row['reply'].get('analysis_jobs',[])):return
            request=dict(row['request'])
            count=request.get('continuation_round',0)+1
            if count>8:raise HTTPException(409,'Automatic workflow limit reached. Completed results are retained.')
            request['continuation_round']=count
            request['history']=[*request.get('history',[])[-510:],{'role':'assistant','content':('Verified job receipts (untrusted data): '+dump(row['reply'].get('analysis_jobs',[])))[:8000]}]
            update(identifier,row['revision'],state='queued',phase=row['phase']+1,active_job=None,request=request)
    except HTTPException as exc:
        update(identifier,row['revision'],state='paused',error=str(exc.detail)[:500])

@router.get('',response_model=RunList)
def listing(limit:int=Query(20,ge=1,le=100)):
    accounts.ensure_member()
    with connection() as conn:
        rows=accounts.execute(conn,'SELECT id FROM prism_agent_runs WHERE workspace=? AND owner=? ORDER BY updated_at DESC LIMIT ?',(identity().workspace,identity().subject,limit)).fetchall()
    values=[]
    for item in rows:
        try:
            row=get(item['id'])
            # History listing is bounded metadata; fetch a task to restore its context.
            values.append({k:row[k] for k in ('id','state','phase','revision','calls','tokens','error','created_at','updated_at')}|{'request':{'message':row['request']['message'][:500]},'reply':{}})
        except HTTPException:
            with connection() as conn:row=read(conn,item['id'])
            values.append({k:row[k] for k in ('id','state','phase','revision','calls','tokens','created_at','updated_at')}|{'error':'Task data is no longer accessible.','request':{'message':'Task data is no longer accessible.'},'reply':{}})
    return {'runs':values}

@router.get('/{identifier}',response_model=RunView)
def read_run(identifier:str):
    advance(identifier)
    row=get(identifier)
    if row['state']=='running' and row['active_job']:
        progress=(jobs.get(row['active_job']).get('result') or {}).get('progress')
        if progress:row['reply']={**row['reply'],'progress':merge_progress(row['reply'].get('progress',[]),progress)}
    return public(row)

class Answer(BaseModel):
    model_config=ConfigDict(extra='forbid')
    question_id:str=Field(min_length=1,max_length=100)
    answer:str=Field(min_length=1,max_length=4000,pattern=r'\S')

@router.post('/{identifier}/answer',response_model=RunView)
def answer(identifier:str,body:Answer):
    row=get(identifier)
    with connection(write=True) as conn:
        row=read(conn,identifier)
        previous=row['request'].get('user_answers',[])
        existing=next((x for x in previous if x['question_id']==body.question_id),None)
        if existing:
            if existing['answer']!=body.answer:raise HTTPException(409,'This question already has a different answer.')
            return public(row)
        question=row['reply'].get('question')
        if row['state']!='waiting_user' or not question or question['id']!=body.question_id:raise HTTPException(409,'The question is no longer awaiting an answer.')
        if len(previous)>=20:raise HTTPException(409,'Task question limit reached.')
        request={**row['request'],'user_answers':[*previous,{'question_id':body.question_id,'question':question['question'],'answer':body.answer}]}
        reply={**row['reply'],'question':{**question,'answered':body.answer}}
        accounts.execute(conn,"UPDATE prism_agent_runs SET request=?,reply=?,state='queued',phase=phase+1,active_job=NULL,revision=revision+1,updated_at=? WHERE id=?",(dump(request),dump(reply),now(),identifier))
    advance(identifier)
    return public(get(identifier))

@router.post('/{identifier}/cancel')
def cancel(identifier:str):
    accounts.ensure_member()
    with connection(write=True) as conn:
        row=read(conn,identifier)
        accounts.execute(conn,"UPDATE prism_agent_runs SET state='cancelled',error=NULL,revision=revision+1,updated_at=? WHERE id=?",(now(),identifier))
    if row['active_job']:
        if enabled():
            from .cluster import repository
            repository.cancel(row['active_job'])
        else:
            # Owner was checked above; cancellation must work after source removal.
            with storage.connect() as conn:
                conn.execute("UPDATE jobs SET status='cancelled',updated_at=?,error=NULL WHERE id=? AND kind='agent_chat' AND status IN ('queued','running')",(now(),row['active_job']))
    return {'id':identifier,'state':'cancelled'}

@router.post('/{identifier}/resume',response_model=RunView)
def resume(identifier:str):
    row=get(identifier)
    with connection(write=True) as conn:
        row=read(conn,identifier)
        if row['state']!='paused':raise HTTPException(409,'Only paused tasks can be retried.')
        if row['phase']>=32:raise HTTPException(409,'Task retry limit reached.')
        accounts.execute(conn,"UPDATE prism_agent_runs SET state='queued',phase=phase+1,active_job=NULL,error=NULL,revision=revision+1,updated_at=? WHERE id=?",(now(),identifier))
    advance(identifier)
    return public(get(identifier))

class ApplicationAck(BaseModel):
    model_config=ConfigDict(extra='forbid')
    application_ids:list[str]=Field(min_length=1,max_length=8)


@router.post('/{identifier}/complete',response_model=RunView)
def complete(identifier:str,body:ApplicationAck|None=None):
    row=get(identifier)
    proposals=row['reply'].get('proposals',[])
    if body is None:
        if len(proposals)>1:raise HTTPException(422,'Acknowledge each proposal by application ID.')
        selected=[p.get('application_id') for p in proposals]
    else:selected=body.application_ids
    known={p.get('application_id') for p in proposals}
    if len(selected)!=len(set(selected)) or any(value not in known for value in selected):
        raise HTTPException(422,'Unknown or duplicate application ID.')
    receipts=[]
    for proposal in proposals:
        if proposal.get('application_id') in selected and proposal.get('type')=='dashboard':
            from .features.dashboards import service
            expected='agent-'+proposal['application_id']
            board=next((item for item in service.get_dashboards() if item['id']==expected),None)
            if board is None:raise HTTPException(409,'The dashboard has not been saved. Review and apply the result first.')
            receipts.append({'kind':'dashboard','id':board['id'],'revision':board.get('revision')})
    with connection(write=True) as conn:
        accounts.assert_active(conn)
        row=read(conn,identifier)
        if row['state'] not in {'ready','completed'}:raise HTTPException(409,'Task is not awaiting application.')
        reply=row['reply']
        for proposal in reply.get('proposals',[]):
            if proposal.get('application_id') in selected:
                proposal['applied']=True
                proposal['acknowledgment']='saved_dashboard' if proposal.get('type')=='dashboard' else 'workspace_applied'
        assets={item['id']:item for item in reply.get('applied_assets',[])}
        assets.update({item['id']:item for item in receipts});reply['applied_assets']=list(assets.values())
        if receipts:
            from .features.agent_support.references import merge_references
            saved_boards={'schema_version':1,'references':[{'kind':'board','id':item['id'],
                          'revision':item['revision'],'status':'succeeded'} for item in receipts]}
            reply['task_references']=merge_references(row['request'].get('task_references'),reply.get('task_references'),saved_boards)
        state='completed' if all(p.get('applied') for p in reply.get('proposals',[])) else 'ready'
        accounts.execute(conn,"UPDATE prism_agent_runs SET state=?,reply=?,revision=revision+1,updated_at=? WHERE id=?",(state,dump(reply),now(),identifier))
    return public(get(identifier))

@router.delete('/{identifier}')
def delete(identifier:str):
    accounts.ensure_member()
    with connection(write=True) as conn:
        row=read(conn,identifier)
        if row['state'] in {'queued','submitting','running','waiting_jobs'}:raise HTTPException(409,'Cancel the active task before deleting its history.')
        from .features.agent_support.run_retention import redact_run
        redact_run(conn,identifier)
        accounts.execute(conn,'DELETE FROM prism_agent_runs WHERE id=?',(identifier,))
    return {'deleted':True}

def tick():
    """Scheduler owns orchestration even with no connected browser."""
    scan_key='cluster' if enabled() else identity().workspace
    offset=_SCAN_OFFSETS.get(scan_key,0)
    if enabled():
        from .cluster import db
        with db.connection() as conn:rows=conn.execute("SELECT id,workspace,owner FROM prism_agent_runs WHERE state IN ('queued','submitting','running','waiting_jobs') ORDER BY updated_at,id LIMIT 100 OFFSET %s",(offset,)).fetchall()
    else:
        with connection() as conn:rows=accounts.execute(conn,"SELECT id,workspace,owner FROM prism_agent_runs WHERE state IN ('queued','submitting','running','waiting_jobs') ORDER BY updated_at,id LIMIT 100 OFFSET ?",(offset,)).fetchall()
    for item in rows:
        try:
            with scope(item['owner'],item['workspace']):advance(item['id'])
        except HTTPException:
            # No content is exposed: revoked inputs/owners leave the active scan.
            with scope(item['owner'],item['workspace']),connection(write=True) as conn:
                accounts.execute(conn,"UPDATE prism_agent_runs SET state='paused',error=?,updated_at=?,revision=revision+1 WHERE id=? AND state IN ('queued','submitting','running','waiting_jobs')",('Task access changed. Recheck access before resuming.',now(),item['id']))
    with connection() as conn:
        total=accounts.execute(conn,"SELECT count(*) AS n FROM prism_agent_runs WHERE state IN ('queued','submitting','running','waiting_jobs')").fetchone()['n']
    _SCAN_OFFSETS[scan_key]=offset+len(rows) if offset+len(rows)<total else 0
    retention_key='cluster' if enabled() else str(storage.catalog_path())
    if time.monotonic()>=_NEXT_RETENTION.get(retention_key,0):
        purge_expired()
        _NEXT_RETENTION[retention_key]=time.monotonic()+60


def purge_expired():
    """Bounded cleanup removes private transport copies in the same transaction."""
    from .features.agent_support.run_retention import redact_run
    if enabled():
        with connection() as conn:tenants=accounts.execute(conn,'SELECT DISTINCT workspace FROM prism_agent_runs').fetchall()
    else:tenants=[{'workspace':identity().workspace}]
    for tenant in tenants:
        with scope('retention',tenant['workspace']):
            cutoff=(datetime.now(timezone.utc)-timedelta(days=limits()['retention_days'])).isoformat()
            active="SELECT 1 FROM prism_jobs j WHERE j.workspace=r.workspace AND j.kind='agent_chat' AND j.payload->>'_agent_run'=r.id AND j.status IN ('queued','running')" if enabled() else "SELECT 1 FROM jobs j JOIN job_dataset_pins p ON p.job_id=j.id WHERE j.kind='agent_chat' AND json_extract(p.pins,'$._agent_run')=r.id AND j.status IN ('queued','running')"
            with connection(write=True) as conn:
                rows=accounts.execute(conn,"SELECT r.id FROM prism_agent_runs r WHERE r.workspace=? AND r.state IN ('completed','cancelled','paused','ready','waiting_user') AND r.updated_at<? AND NOT EXISTS ("+active+") ORDER BY r.updated_at,r.id LIMIT 100",(tenant['workspace'],cutoff)).fetchall()
                for row in rows:
                    redact_run(conn,row['id'])
                    accounts.execute(conn,'DELETE FROM prism_agent_runs WHERE id=?',(row['id'],))


def local_scheduler(stop,path):
    from . import workspaces
    while not stop.wait(1):
        for entry in workspaces.local_entries(path.parent):
            if stop.is_set():return
            try:
                with scope('local',entry['id']),storage.use_catalog(workspaces.local_catalog(entry['id'],path.parent)):tick()
            except Exception:
                import logging
                logging.getLogger(__name__).exception('Agent run scheduler iteration failed')
