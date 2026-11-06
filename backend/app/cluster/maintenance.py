"""Conservative, operator-invoked retention. Dry-run is always the default.

Only unreferenced, aged service-owned object categories are eligible. No dataset,
analysis job or model is deleted by this command. Inbox data is operator-owned.
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone
from psycopg import sql
from . import db, blobs

MANAGED = {'data', 'uploads', 'exports', 'models', 'connections'}
ACTIVE = {'queued', 'running', 'open', 'uploading', 'completing'}
# Payload-free logs and scalar policies cannot reference blob keys. Do not scan
# or lock potentially large request histories during object collection.
NON_REFERENCES={'prism_activity','prism_account_audit','prism_source_audit','prism_user_access','prism_log_policy','prism_asset_policy','prism_smtp'}


def object_keys(value):
    if isinstance(value, str):
        if value.startswith('workspaces/'):
            yield value
        elif value[:1] in {'{','['}:
            try:yield from object_keys(json.loads(value))
            except ValueError:pass
    elif isinstance(value, dict):
        for item in value.values():
            yield from object_keys(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from object_keys(item)


def tables(conn):
    return [row['tablename'] for row in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'prism_%' ORDER BY tablename").fetchall() if row['tablename'] not in NON_REFERENCES]


def references(conn, names, now, deadline=None):
    import hashlib
    protected, active = set(), set()
    for name in names:
        if deadline:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError('GC reference scan budget exhausted')
            conn.execute("SELECT set_config('statement_timeout',%s,true)",(str(max(1,int(remaining*1000))),))
        query = sql.SQL('SELECT row_to_json(t) AS row FROM {} t').format(sql.Identifier(name))
        for record in conn.execute(query):
            if deadline and time.monotonic()>deadline:raise TimeoutError('GC reference scan budget exhausted')
            row = record['row']
            # Closed direct-upload sessions are not permanent retention roots.
            # Completed job payloads already protect their accepted descriptor.
            if name == 'prism_upload_sessions':
                if row.get('status') != 'open':
                    continue
            protected.update(object_keys(row))
            if row.get('status') in ACTIVE and row.get('workspace'):
                active.add('workspaces/' + hashlib.sha256(row['workspace'].encode()).hexdigest() + '/')
    return protected, active


def eligible(key):
    parts = key.split('/')
    return len(parts) >= 4 and parts[0] == 'workspaces' and len(parts[1]) == 64 and parts[2] in MANAGED and '..' not in parts


def collect(*, apply=False, grace_seconds=86400, limit=100, now=None, workspace=None):
    """Recheck references under write-blocking locks immediately before deletion.

    Apply rechecks under the original adoption fence for each object separately.
    Database scan and object-store deadlines bound each transaction; large
    catalogs that exceed the budget are deferred rather than deleted unsafely.
    ``now`` is injectable for real-object age tests, never exposed by the CLI.
    """
    if grace_seconds < 3600 or not 1 <= limit <= 1000:
        raise ValueError('GC requires at least one hour grace and a batch limit of 1–1000')
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=grace_seconds)
    client = blobs.client()
    inventory = []
    import hashlib
    scan_prefix = 'workspaces/' + hashlib.sha256(workspace.encode()).hexdigest() + '/' if workspace else 'workspaces/'
    for page in client.get_paginator('list_objects_v2').paginate(Bucket=blobs.bucket(), Prefix=scan_prefix):
        inventory.extend(item for item in page.get('Contents', []) if eligible(item['Key']) and item['LastModified'] < cutoff)
    report = {'dry_run': not apply, 'grace_seconds': grace_seconds, 'candidates': [], 'deleted': [], 'protected': 0, 'changed': 0}
    # Dry-run takes no mutation locks. Apply rechecks one object per short
    # transaction, so network latency is never multiplied by the whole batch.
    if not apply:
        with db.connection() as conn:protected,active=references(conn,tables(conn),now)
        for item in sorted(inventory,key=lambda row:row['Key']):
            key=item['Key']
            if key in protected or any(key.startswith(prefix) for prefix in active):
                report['protected']+=1;continue
            report['candidates'].append({'key':key,'size':item['Size'],'etag':item['ETag']})
            if len(report['candidates'])>=limit:break
        return report
    report['deferred']=0;report['max_lock_seconds']=0
    client=blobs.client(timeout_seconds=1)
    for item in sorted(inventory,key=lambda row:row['Key']):
        if len(report['candidates'])>=limit:break
        started=time.monotonic();deadline=started+5
        try:
            with db.connection() as conn:
                conn.execute("SET LOCAL lock_timeout='1s'")
                conn.execute("SET LOCAL statement_timeout='5s'")
                conn.execute('SELECT pg_advisory_xact_lock(74213179)')
                conn.execute('SELECT pg_advisory_xact_lock(74213177)')
                names=tables(conn)
                for name in names:
                    if time.monotonic()>=deadline:raise TimeoutError('GC lock budget exhausted')
                    conn.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE').format(sql.Identifier(name)))
                protected,active=references(conn,names,now,deadline=deadline-2.1)
                key=item['Key']
                if key in protected or any(key.startswith(prefix) for prefix in active):
                    report['protected']+=1;continue
                if time.monotonic()>deadline-2.1:raise TimeoutError('GC reference scan budget exhausted')
                report['candidates'].append({'key':key,'size':item['Size'],'etag':item['ETag']})
                head=client.head_object(Bucket=blobs.bucket(),Key=key)
                if head['ETag']!=item['ETag'] or head['LastModified']>=cutoff:
                    report['changed']+=1;continue
                request={'Bucket':blobs.bucket(),'Key':key}
                if head.get('VersionId'):request['VersionId']=head['VersionId']
                client.delete_object(**request)
                report['deleted'].append(key)
        except TimeoutError:
            report['deferred']+=1
            break
        finally:
            report['max_lock_seconds']=max(report['max_lock_seconds'],round(time.monotonic()-started,3))
    return report


def retain_outbox(*, apply=False, days=7):
    """Prune only old delivered transport rows for terminal jobs, never jobs."""
    if days < 1:
        raise ValueError('Retention must be at least one day')
    condition = """o.delivered_at < now() - (%s * interval '1 day')
        AND j.status IN ('succeeded','failed','cancelled') AND o.job_id=j.id"""
    with db.connection() as conn:
        count = conn.execute('SELECT count(*) AS n FROM prism_outbox o,prism_jobs j WHERE '+condition,(days,)).fetchone()['n']
        if apply:
            conn.execute('DELETE FROM prism_outbox o USING prism_jobs j WHERE '+condition,(days,))
    return {'dry_run':not apply,'eligible_rows':count,'retention_days':days}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Actually delete eligible aged objects/transport rows')
    parser.add_argument('--grace-hours', type=int, default=24)
    parser.add_argument('--limit', type=int, default=100)
    parser.add_argument('--workspace', help='Restrict object collection to this workspace')
    parser.add_argument('--outbox-days', type=int, default=7)
    args = parser.parse_args()
    print(json.dumps({'objects':collect(apply=args.apply,grace_seconds=args.grace_hours*3600,limit=args.limit,workspace=args.workspace),
                      'outbox':retain_outbox(apply=args.apply,days=args.outbox_days)},default=str))


if __name__ == '__main__':
    main()
