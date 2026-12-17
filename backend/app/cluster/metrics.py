"""Workspace status and global metrics for the operator listener and CLI."""
import argparse
import asyncio
import hmac
import json
import os
import shutil
from fastapi import APIRouter, HTTPException, Request, Response
from . import db
from .context import enabled, identity

router = APIRouter(prefix='/api/operations', tags=['operations'])


def snapshot(workspace=None, *, include_disk=True):
    with db.connection() as conn:
        from .component_progress import snapshot as scheduler_progress
        progress=scheduler_progress(conn) if workspace is None else {}
        rows = conn.execute('SELECT status,count(*) AS n FROM prism_jobs WHERE (%s::text IS NULL OR workspace=%s) GROUP BY status',(workspace,workspace)).fetchall()
        counts = {row['status']:row['n'] for row in rows}
        waiting = conn.execute("SELECT coalesce(max(extract(epoch FROM now()-created_at)),0) AS age FROM prism_jobs WHERE status='queued' AND (%s::text IS NULL OR workspace=%s)",(workspace,workspace)).fetchone()['age']
        outbox = conn.execute("SELECT count(*) AS n,coalesce(max(extract(epoch FROM now()-o.available_at)),0) AS age FROM prism_outbox o JOIN prism_jobs j ON j.id=o.job_id WHERE delivered_at IS NULL AND (%s::text IS NULL OR j.workspace=%s)",(workspace,workspace)).fetchone()
        expired = conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status='running' AND lease_until<now() AND (%s::text IS NULL OR workspace=%s)",(workspace,workspace)).fetchone()['n']
        failed = conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status='failed' AND updated_at>now()-interval '1 hour' AND (%s::text IS NULL OR workspace=%s)",(workspace,workspace)).fetchone()['n']
        runs = conn.execute("SELECT state,count(*) AS n,coalesce(sum(calls),0) AS calls,coalesce(sum(tokens),0) AS tokens,coalesce(max(phase),0) AS phase,coalesce(max(extract(epoch FROM now()-updated_at::timestamptz)),0) AS age FROM prism_agent_runs WHERE (%s::text IS NULL OR workspace=%s) GROUP BY state",(workspace,workspace)).fetchall()
    values = {**progress,'jobs':counts,'oldest_queued_seconds':float(waiting),'pending_outbox':outbox['n'],
              'oldest_outbox_seconds':max(0,float(outbox['age'])),'expired_leases':expired,'failed_last_hour':failed,
              'agent_runs':{row['state']:int(row['n']) for row in runs},
              'agent_retained_calls':sum(int(row['calls']) for row in runs),
              'agent_retained_reserved_tokens':sum(int(row['tokens']) for row in runs),
              'agent_max_phase':max((int(row['phase']) for row in runs),default=0),
              'agent_oldest_active_update_seconds':max((max(0,float(row['age'])) for row in runs if row['state'] in {'queued','submitting','running','waiting_jobs'}),default=0)}
    alerts = []
    thresholds = [('oldest_queued_seconds','PRISM_ALERT_QUEUE_SECONDS',300),('oldest_outbox_seconds','PRISM_ALERT_OUTBOX_SECONDS',60),('expired_leases','PRISM_ALERT_EXPIRED_LEASES',1),('failed_last_hour','PRISM_ALERT_FAILED_JOBS',5)]
    for name, setting, default in thresholds:
        threshold=float(os.environ.get(setting,str(default)))
        if values[name] >= threshold:
            alerts.append({'metric':name,'value':values[name],'threshold':threshold,'severity':'warning'})
    if workspace is None and include_disk:
        root=os.environ.get('DATA_VIZ_DATA_DIR','/tmp')
        os.makedirs(root,exist_ok=True)
        disk=shutil.disk_usage(root)
        values['disk_free_bytes']=disk.free
        values['disk_used_ratio']=(disk.total-disk.free)/disk.total
        if values['disk_used_ratio']>=float(os.environ.get('PRISM_ALERT_DISK_RATIO','.85')):
            alerts.append({'metric':'disk_used_ratio','value':values['disk_used_ratio'],'threshold':.85,'severity':'warning'})
    if values.get('source_scheduler_stale'):
        alerts.append({'metric':'source_scheduler_stale','value':1,'threshold':1,'severity':'warning'})
    return {**values,'alerts':alerts}


@router.get('')
def workspace_status():
    if not enabled():
        raise HTTPException(404,'운영 상태는 cluster 모드에서 사용할 수 있습니다.')
    return snapshot(identity().workspace)


def prometheus(value):
    lines=['# HELP prism_jobs Number of persisted jobs by state', '# TYPE prism_jobs gauge']
    job_states = {'queued', 'running', 'succeeded', 'failed', 'cancelled'}
    job_counts = {state: value['jobs'].get(state, 0) for state in job_states}
    job_counts['other'] = sum(count for state, count in value['jobs'].items() if state not in job_states)
    for state, count in sorted(job_counts.items()):
        lines.append(f'prism_jobs{{status="{state}"}} {count}')
    lines += ['# HELP prism_agent_runs Retained agent runs by bounded state', '# TYPE prism_agent_runs gauge']
    # No owner, workspace, model, run IDs or transcript data become metric labels.
    allowed={'queued','submitting','running','waiting_jobs','waiting_user','ready','paused','completed','cancelled'}
    counts={}
    for state,count in value.get('agent_runs',{}).items():
        label=state if state in allowed else 'other'
        counts[label]=counts.get(label,0)+count
    for state,count in sorted(counts.items()):
        lines.append(f'prism_agent_runs{{status="{state}"}} {count}')
    for key, number in value.items():
        if isinstance(number,(float,int)):
            lines += [f'# TYPE prism_{key} gauge',f'prism_{key} {number}']
    lines.append(f'prism_alerts {len(value["alerts"])}')
    return '\n'.join(lines)+'\n'


def listener(token):
    from fastapi import FastAPI

    if len(token) < 32 or not token.isascii() or any(char.isspace() for char in token):
        raise ValueError('The metrics bearer token must be at least 32 non-whitespace ASCII characters')
    authorization = ('Bearer ' + token).encode('ascii')
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get('/metrics')
    async def scrape(request: Request):
        headers = request.headers.getlist('authorization')
        if len(headers) != 1 or not hmac.compare_digest(headers[0].encode('latin-1'), authorization):
            return Response(status_code=401, headers={'WWW-Authenticate': 'Bearer'})
        try:
            body = prometheus(await asyncio.to_thread(snapshot, include_disk=False))
        except Exception:
            return Response(status_code=503)
        return Response(body, media_type='text/plain; version=0.0.4', headers={'Cache-Control': 'no-store'})

    return app


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prometheus',action='store_true')
    mode.add_argument('--listen',action='store_true')
    args=parser.parse_args()
    if args.listen:
        import uvicorn

        uvicorn.run(listener(os.environ['PRISM_METRICS_TOKEN']), host='0.0.0.0', port=9464,
                    ssl_certfile='/metrics-tls/tls.crt', ssl_keyfile='/metrics-tls/tls.key',
                    access_log=False, limit_concurrency=8)
        return
    value=snapshot()
    print(prometheus(value) if args.prometheus else json.dumps(value),end='\n')


if __name__=='__main__': main()


@router.get('/capacity')
def capacity_status():
    from .. import accounts
    from ..features.jobs.resources import admission, units, limit
    from . import scheduling
    accounts.require_admin()
    if not enabled():
        return admission.snapshot()
    with db.connection() as conn:
        rows=conn.execute("""SELECT kind,count(*) AS n FROM prism_jobs j WHERE workspace=%s AND
            ((status='running' AND lease_until>now()) OR (status='queued' AND EXISTS
            (SELECT 1 FROM prism_dispatch_reservations r WHERE r.job_id=j.id AND r.expires_at>now()))) GROUP BY kind""",(identity().workspace,)).fetchall()
        queued=conn.execute("SELECT kind,count(*) AS n FROM prism_jobs WHERE workspace=%s AND status='queued' GROUP BY kind",(identity().workspace,)).fetchall()
    return {'scope':'workspace','cost_basis':'operation_class_credits_not_memory_limit',
            'blocked_jobs':sum(row['n'] for row in queued if units(row['kind'])>scheduling.resource_capacity(row['kind'])),
            'reserved_units':{lane:sum(row['n']*units(row['kind']) for row in rows if scheduling.lane(row['kind'])==lane) for lane in ('interactive','batch')},
            'limits':{'interactive_units':scheduling.resource_capacity('chart'),'batch_units':scheduling.resource_capacity('analysis'),
                      'actor_running_per_lane':limit('PRISM_ACTOR_RUNNING_PER_LANE',2),
                      'actor_pending_jobs':limit('PRISM_ACTOR_MAX_JOBS',10)}}
