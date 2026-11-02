"""Workspace-safe operational status and operator-only global metrics CLI."""
import argparse
import json
import os
import shutil
from fastapi import APIRouter, HTTPException
from . import db
from .context import enabled, identity

router = APIRouter(prefix='/api/operations', tags=['operations'])


def snapshot(workspace=None):
    with db.connection() as conn:
        rows = conn.execute('SELECT status,count(*) AS n FROM prism_jobs WHERE (%s::text IS NULL OR workspace=%s) GROUP BY status',(workspace,workspace)).fetchall()
        counts = {row['status']:row['n'] for row in rows}
        waiting = conn.execute("SELECT coalesce(max(extract(epoch FROM now()-created_at)),0) AS age FROM prism_jobs WHERE status='queued' AND (%s::text IS NULL OR workspace=%s)",(workspace,workspace)).fetchone()['age']
        outbox = conn.execute("SELECT count(*) AS n,coalesce(max(extract(epoch FROM now()-o.available_at)),0) AS age FROM prism_outbox o JOIN prism_jobs j ON j.id=o.job_id WHERE delivered_at IS NULL AND (%s::text IS NULL OR j.workspace=%s)",(workspace,workspace)).fetchone()
        expired = conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status='running' AND lease_until<now() AND (%s::text IS NULL OR workspace=%s)",(workspace,workspace)).fetchone()['n']
        failed = conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status='failed' AND updated_at>now()-interval '1 hour' AND (%s::text IS NULL OR workspace=%s)",(workspace,workspace)).fetchone()['n']
    values = {'jobs':counts,'oldest_queued_seconds':float(waiting),'pending_outbox':outbox['n'],
              'oldest_outbox_seconds':max(0,float(outbox['age'])),'expired_leases':expired,'failed_last_hour':failed}
    alerts = []
    thresholds = [('oldest_queued_seconds','PRISM_ALERT_QUEUE_SECONDS',300),('oldest_outbox_seconds','PRISM_ALERT_OUTBOX_SECONDS',60),('expired_leases','PRISM_ALERT_EXPIRED_LEASES',1),('failed_last_hour','PRISM_ALERT_FAILED_JOBS',5)]
    for name, setting, default in thresholds:
        threshold=float(os.environ.get(setting,str(default)))
        if values[name] >= threshold:
            alerts.append({'metric':name,'value':values[name],'threshold':threshold,'severity':'warning'})
    if workspace is None:
        root=os.environ.get('DATA_VIZ_DATA_DIR','/tmp')
        os.makedirs(root,exist_ok=True)
        disk=shutil.disk_usage(root)
        values['disk_free_bytes']=disk.free
        values['disk_used_ratio']=(disk.total-disk.free)/disk.total
        if values['disk_used_ratio']>=float(os.environ.get('PRISM_ALERT_DISK_RATIO','.85')):
            alerts.append({'metric':'disk_used_ratio','value':values['disk_used_ratio'],'threshold':.85,'severity':'warning'})
    return {**values,'alerts':alerts}


@router.get('')
def workspace_status():
    if not enabled():
        raise HTTPException(404,'운영 상태는 cluster 모드에서 사용할 수 있습니다.')
    return snapshot(identity().workspace)


def prometheus(value):
    lines=['# HELP prism_jobs Number of persisted jobs by state', '# TYPE prism_jobs gauge']
    for state, count in sorted(value['jobs'].items()):
        lines.append(f'prism_jobs{{status="{state}"}} {count}')
    for key, number in value.items():
        if isinstance(number,(float,int)):
            lines += [f'# TYPE prism_{key} gauge',f'prism_{key} {number}']
    lines.append(f'prism_alerts {len(value["alerts"])}')
    return '\n'.join(lines)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prometheus',action='store_true')
    args=parser.parse_args();value=snapshot()
    print(prometheus(value) if args.prometheus else json.dumps(value),end='\n')


if __name__=='__main__': main()
