"""Payload-free operation history and bounded, workspace-scoped retention."""
import argparse
import json
import logging
from datetime import datetime,timedelta,timezone
from uuid import uuid4
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field
from . import accounts
from .cluster.context import identity,enabled,scope

router=APIRouter(prefix='/api/admin',tags=['activity'])
CURSOR_SCHEMA='''CREATE TABLE IF NOT EXISTS prism_retention_cursors (
 workspace TEXT NOT NULL,stream TEXT NOT NULL,stamp TEXT NOT NULL,cursor_key TEXT NOT NULL,
 PRIMARY KEY(workspace,stream));
'''
SCHEMA=CURSOR_SCHEMA+'''CREATE TABLE IF NOT EXISTS prism_user_access (
 workspace TEXT NOT NULL,subject TEXT NOT NULL,last_seen_at TEXT NOT NULL,PRIMARY KEY(workspace,subject));
CREATE TABLE IF NOT EXISTS prism_activity (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,subject TEXT NOT NULL,kind TEXT NOT NULL,
 operation TEXT NOT NULL,status TEXT NOT NULL,duration_ms INTEGER NOT NULL,created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS prism_activity_workspace ON prism_activity(workspace,created_at);
CREATE INDEX IF NOT EXISTS prism_activity_actor ON prism_activity(workspace,subject,created_at);
CREATE TABLE IF NOT EXISTS prism_log_policy (
 workspace TEXT PRIMARY KEY,activity_days INTEGER NOT NULL,audit_days INTEGER NOT NULL,
 revision INTEGER NOT NULL,last_cleanup_at TEXT,last_deleted TEXT NOT NULL);
'''

def migrate(conn):conn.execute(SCHEMA)
def migrate_retention_cursors(conn):conn.execute(CURSOR_SCHEMA)

def retention_page(conn,stream,query,args,limit,apply):
    """Advance bounded scans past protected rows; wrap to recheck them later."""
    cursor=execute(conn,'SELECT stamp,cursor_key FROM prism_retention_cursors WHERE workspace=? AND stream=?',(identity().workspace,stream)).fetchone()
    base='SELECT * FROM ('+query+') retention_candidates'
    order=' ORDER BY retention_stamp,retention_key LIMIT ?'
    if cursor:
        rows=execute(conn,base+' WHERE (retention_stamp>? OR (retention_stamp=? AND retention_key>?))'+order,(*args,cursor['stamp'],cursor['stamp'],cursor['cursor_key'],limit)).fetchall()
    else:rows=execute(conn,base+order,(*args,limit)).fetchall()
    if cursor and not rows:rows=execute(conn,base+order,(*args,limit)).fetchall()
    if apply:
        if len(rows)==limit:
            last=rows[-1]
            execute(conn,'''INSERT INTO prism_retention_cursors VALUES (?,?,?,?)
                ON CONFLICT(workspace,stream) DO UPDATE SET stamp=excluded.stamp,cursor_key=excluded.cursor_key''',
                (identity().workspace,stream,str(last['retention_stamp']),last['retention_key']))
        else:execute(conn,'DELETE FROM prism_retention_cursors WHERE workspace=? AND stream=?',(identity().workspace,stream))
    return rows
def now():return datetime.now(timezone.utc)
def stamp():return now().isoformat()
def execute(conn,sql,args=()):return accounts.execute(conn,sql,args)
def policy_in(conn):
    execute(conn,"INSERT INTO prism_log_policy VALUES (?,90,365,1,NULL,'{}') ON CONFLICT(workspace) DO NOTHING",(identity().workspace,))
    return dict(execute(conn,'SELECT * FROM prism_log_policy WHERE workspace=?',(identity().workspace,)).fetchone())

def touch():
    with accounts.connection() as conn:
        current=stamp();threshold=(now()-timedelta(seconds=60)).isoformat()
        touched=execute(conn,'''INSERT INTO prism_user_access VALUES (?,?,?) ON CONFLICT(workspace,subject)
          DO UPDATE SET last_seen_at=excluded.last_seen_at WHERE prism_user_access.last_seen_at<?
          RETURNING workspace''',(identity().workspace,identity().subject,current,threshold)).fetchone()
        # The default retention policy needs initialization, not two more reads/
        # writes on every chart request or job-observation poll.
        if touched is not None: policy_in(conn)

def record(kind,operation,status,duration_ms=0,conn=None):
    """Only caller-selected templates/enums, never raw URLs, payloads or errors."""
    def insert(c):
        policy_in(c)
        execute(c,'INSERT INTO prism_activity VALUES (?,?,?,?,?,?,?,?)',(uuid4().hex,identity().workspace,identity().subject,kind,operation[:200],str(status)[:40],max(0,int(duration_ms)),stamp()))
    if conn is not None:insert(conn)
    else:
        with accounts.connection() as c:insert(c)

def safe_record(*args):
    try:record(*args)
    except Exception as exc:logging.getLogger(__name__).error('Operation history write failed (%s)',type(exc).__name__)

def access_times(conn,subjects):
    if not subjects:return {}
    rows=execute(conn,'SELECT subject,last_seen_at FROM prism_user_access WHERE workspace=? AND subject IN ('+','.join('?' for _ in subjects)+')',(identity().workspace,*subjects)).fetchall()
    return {r['subject']:r['last_seen_at'] for r in rows}

class PolicyUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    activity_days:int=Field(ge=1,le=3650)
    audit_days:int=Field(ge=1,le=3650)
    revision:int=Field(ge=1)

@router.get('/log-policy')
def get_policy():
    accounts.require_admin()
    with accounts.connection() as conn:return policy_in(conn)

@router.patch('/log-policy')
def set_policy(spec:PolicyUpdate):
    accounts.require_admin()
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn);old=policy_in(conn)
        if old['revision']!=spec.revision:raise HTTPException(409,'보존 정책이 변경되었습니다. 새로고침하세요.')
        execute(conn,'UPDATE prism_log_policy SET activity_days=?,audit_days=?,revision=revision+1 WHERE workspace=?',(spec.activity_days,spec.audit_days,identity().workspace))
        accounts.audit(conn,identity().subject,'log_policy.update',{'before':{k:old[k] for k in ['activity_days','audit_days']},'after':spec.model_dump(exclude={'revision'})})
        return policy_in(conn)

@router.get('/activity')
def history(subject:str=Query(default='',max_length=200),offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)):
    accounts.require_admin()
    where='workspace=?';args=[identity().workspace]
    if subject:where+=' AND subject=?';args.append(subject)
    with accounts.connection() as conn:
        rows=execute(conn,'SELECT * FROM prism_activity WHERE '+where+' ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?',(*args,limit,offset)).fetchall()
    return {'events':[dict(r) for r in rows],'offset':offset,'limit':limit}

def collect(*,apply=False,limit=1000,instant=None,scheduled=False,admin=False):
    if not 1<=limit<=10000:raise ValueError('Batch size must be 1–10000')
    instant=instant or now()
    with accounts.connection(write=apply) as conn:
        if apply:
            from . import assets
            assets.lock(conn)
        if admin:accounts.require_admin_in(conn)
        policy=policy_in(conn)
        if scheduled and policy['last_cleanup_at'] and policy['last_cleanup_at']>(instant-timedelta(hours=1)).isoformat():return {'skipped':True}
        names={r['tablename'] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname=current_schema()").fetchall()} if enabled() else {r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        report={'dry_run':not apply,'batch_limit':limit,'eligible':{},'deleted':{}}
        for table,days in [('prism_activity',policy['activity_days']),('prism_account_audit',policy['audit_days']),('prism_source_audit',policy['audit_days']),('prism_report_deliveries',policy['activity_days'])]:
            if table not in names:continue
            cutoff=(instant-timedelta(days=days)).isoformat()
            condition='workspace=? AND created_at<?'
            if table=='prism_report_deliveries':condition+=" AND status IN ('sent','failed','unknown','partial')"
            params=(identity().workspace,cutoff)
            report['eligible'][table]=execute(conn,f'SELECT count(*) AS n FROM {table} WHERE '+condition,params).fetchone()['n']
            if apply:
                ids=execute(conn,f'SELECT id FROM {table} WHERE '+condition+' ORDER BY created_at,id LIMIT ?',(*params,limit)).fetchall()
                if ids:execute(conn,f'DELETE FROM {table} WHERE workspace=? AND id IN ('+','.join('?' for _ in ids)+')',(identity().workspace,*(r['id'] for r in ids)))
                report['deleted'][table]=len(ids)
        job_report=retain_jobs(conn,names,(instant-timedelta(days=policy['activity_days'])).isoformat(),limit,apply)
        report['eligible']['operational_jobs']=job_report['eligible']
        if apply:report['deleted']['operational_jobs']=job_report['deleted']
        if apply:
            # Backlog remains due on next scheduler tick; each transaction stays bounded.
            backlog=job_report['has_more'] or any(report['eligible'][k]>report['deleted'].get(k,0) for k in report['eligible'])
            execute(conn,'UPDATE prism_log_policy SET last_cleanup_at=?,last_deleted=? WHERE workspace=?',((instant-timedelta(hours=1,seconds=1) if backlog else instant).isoformat(),json.dumps(report['deleted']),identity().workspace))
        return report

@router.get('/log-policy/preview')
def preview():
    accounts.require_admin();return collect()

@router.post('/log-policy/cleanup')
def cleanup():
    accounts.require_admin()
    result=collect(apply=True,admin=True)
    with accounts.connection(write=True) as conn:accounts.audit(conn,identity().subject,'logs.cleanup',result['deleted'])
    return result

def tick():
    """Periodic callers may run on multiple pods; per-workspace lock/recheck fences deletion."""
    cutoff=(now()-timedelta(hours=1)).isoformat()
    with accounts.connection() as conn:
        rows=execute(conn,'SELECT workspace FROM prism_log_policy WHERE last_cleanup_at IS NULL OR last_cleanup_at<? ORDER BY COALESCE(last_cleanup_at,\'\') LIMIT 20',(cutoff,)).fetchall()
    for row in rows:
        with scope('system:retention',row['workspace']):
            collect(apply=True,scheduled=True)
            from . import assets
            assets.collect()
            assets.collect_local_files()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workspace',required=True);parser.add_argument('--apply',action='store_true');parser.add_argument('--limit',type=int,default=1000)
    args=parser.parse_args()
    with scope('system:retention',args.workspace):print(json.dumps(collect(apply=args.apply,limit=args.limit)))



def retain_jobs(conn,names,cutoff,limit,apply):
    """Completed transport/query history only; saved analyses and live asset lineage remain roots."""
    report={'eligible':0,'deleted':0,'has_more':False}
    if enabled():
        conditions=[]
        for table,column in [('prism_datasets','origin_job'),('prism_models','origin_job'),('prism_source_admission','job_id'),('prism_shared_jobs','job_id'),('prism_report_deliveries','job_id')]:
            if table in names:conditions.append(f'NOT EXISTS (SELECT 1 FROM {table} r WHERE r.{column}=j.id)')
        extra=(' AND '+' AND '.join(conditions)) if conditions else ''
        rows=retention_page(conn,'operational_jobs',"SELECT id,kind,result,updated_at AS retention_stamp,id AS retention_key FROM prism_jobs j WHERE workspace=? AND updated_at<? AND status IN ('succeeded','failed','cancelled') AND kind<>'analysis'"+extra,(identity().workspace,cutoff),limit,apply)
    elif identity().workspace=='local':
        rows=retention_page(conn,'operational_jobs',"SELECT id,kind,result,updated_at AS retention_stamp,id AS retention_key FROM jobs WHERE updated_at<? AND status IN ('succeeded','failed','cancelled') AND kind<>'analysis' AND NOT EXISTS(SELECT 1 FROM datasets d WHERE d.id=json_extract(jobs.result,'$.dataset_id')) AND NOT EXISTS(SELECT 1 FROM prism_report_deliveries r WHERE r.job_id=jobs.id)",(cutoff,),limit,apply)
    else:return report
    report['has_more']=len(rows)==limit
    for row in rows:
        identifier=row['id'];protected=False
        if enabled():
            for table,column in [('prism_datasets','origin_job'),('prism_models','origin_job'),('prism_source_admission','job_id'),('prism_shared_jobs','job_id')]:
                if table in names and execute(conn,f'SELECT 1 FROM {table} WHERE {column}=? LIMIT 1',(identifier,)).fetchone():protected=True;break
        else:
            result=json.loads(row['result']) if row['result'] else {}
            if result.get('dataset_id') and execute(conn,'SELECT 1 FROM datasets WHERE id=?',(result['dataset_id'],)).fetchone():protected=True
        if 'prism_report_deliveries' in names and execute(conn,'SELECT 1 FROM prism_report_deliveries WHERE job_id=? LIMIT 1',(identifier,)).fetchone():protected=True
        if row['kind']=='agent_insight':
            from . import assets
            if assets.references(conn,identifier):protected=True
        if protected:continue
        report['eligible']+=1
        if apply:
            if enabled():
                execute(conn,'DELETE FROM prism_outbox WHERE job_id=?',(identifier,))
                execute(conn,'DELETE FROM prism_jobs WHERE workspace=? AND id=?',(identity().workspace,identifier))
            else:
                execute(conn,'DELETE FROM job_dataset_pins WHERE job_id=?',(identifier,))
                execute(conn,'DELETE FROM jobs WHERE id=?',(identifier,))
            report['deleted']+=1
    return report

if __name__=='__main__':main()
