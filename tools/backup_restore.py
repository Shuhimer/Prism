"""Quiesced PostgreSQL + S3 backup, integrity verification and empty-target restore.

Use the configured PRISM_DATABASE_URL/S3 environment. Never prints credentials.
External uploads, API, dispatcher and workers must be stopped for the backup
window; metadata locks additionally prevent concurrent service database writes.
"""
import argparse
import hashlib
import json
import os
import time
import hmac
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from uuid import uuid4
from pathlib import Path
import subprocess
from urllib.parse import urlsplit, unquote, parse_qs
from datetime import datetime, timezone
import psycopg
from psycopg import sql
from app.cluster import blobs, maintenance, db


_REPORT = ContextVar('recovery_report', default=None)


@contextmanager
def phase(name):
    report = _REPORT.get()
    started = time.monotonic()
    value = {'phase':name, 'status':'running'}
    if report is not None: report['phases'].append(value)
    try:
        yield value
        if value['status']=='running':value['status'] = 'passed'
    except BaseException:
        value['status'] = 'failed'
        raise
    finally:
        value['elapsed_seconds'] = round(time.monotonic() - started, 6)


def measured(name):
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            with phase(name): return function(*args, **kwargs)
        return wrapped
    return decorate


def normalized(value):
    # Descriptor ETag/version and copied-object SHA are transport metadata. Their
    # restored values may change; preserve all other application fields in hashes.
    if isinstance(value, str) and value[:1] in {'{','['}:
        try: return {'json_text':normalized(json.loads(value))}
        except ValueError: pass
    if isinstance(value, list): return [normalized(item) for item in value]
    if isinstance(value, dict):
        skipped = {'etag','version','sha256','size'} if isinstance(value.get('key'),str) and 'etag' in value else set()
        return {key:normalized(item) for key,item in value.items() if key not in skipped}
    return value


def database_tables(conn):
    return [row['tablename'] for row in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'prism_%' ORDER BY tablename")]


def descriptors(value):
    if isinstance(value,str) and value[:1] in {'{','['}:
        try:yield from descriptors(json.loads(value))
        except ValueError:pass
    elif isinstance(value,list):
        for item in value:yield from descriptors(item)
    elif isinstance(value,dict):
        if isinstance(value.get('key'),str) and value['key'].startswith('workspaces/') and 'etag' in value:yield value
        for item in value.values():yield from descriptors(item)


def inventory(conn,descriptor_check=None):
    """Stream metadata in primary-key order; never include row values in reports."""
    conn.execute("SET LOCAL TIME ZONE 'UTC'")
    output = {}; references = set()
    for name in database_tables(conn):
        primary = [row['attname'] for row in conn.execute("""SELECT a.attname FROM pg_index i
            JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=ANY(i.indkey)
            WHERE i.indrelid=%s::regclass AND i.indisprimary ORDER BY array_position(i.indkey::smallint[],a.attnum)""", ('public.'+name,))]
        order = sql.SQL(',').join(map(sql.Identifier,primary)) if primary else sql.SQL('row_to_json(t)::text')
        query = sql.SQL('SELECT row_to_json(t) AS row FROM {} t ORDER BY {}').format(sql.Identifier(name),order)
        digestor=hashlib.sha256();count=0
        with conn.cursor(name='recovery_'+uuid4().hex) as cursor:
            cursor.execute(query)
            for record in cursor:
                row=record['row'];count+=1
                digestor.update(json.dumps(normalized(row),sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b'\n')
                if name not in maintenance.NON_REFERENCES and (name!='prism_upload_sessions' or row.get('status')=='open'):
                    references.update(maintenance.object_keys(row))
                    if descriptor_check:
                        for descriptor in descriptors(row):descriptor_check(descriptor)
        output[name]={'rows':count,'sha256':digestor.hexdigest()}
    return output,references


def assert_isolated(manifest):
    if unquote(database_identity())==unquote(manifest['source_database']): raise ValueError('Refusing to restore into the source database')
    if blobs.bucket()==manifest['source_bucket'] and os.environ.get('PRISM_S3_ENDPOINT','')==manifest['source_endpoint']:
        raise ValueError('Refusing to restore into the source bucket')


def database_identity():
    parsed=urlsplit(os.environ['PRISM_DATABASE_URL'])
    return f'{parsed.hostname}:{parsed.port or 5432}/{parsed.path.lstrip("/")}'


def pg_command(program, container=None):
    parsed=urlsplit(os.environ['PRISM_DATABASE_URL']);query=parse_qs(parsed.query)
    env={**os.environ,'PGHOST':parsed.hostname or '', 'PGPORT':str(parsed.port or 5432),
         'PGDATABASE':unquote(parsed.path.lstrip('/')), 'PGUSER':unquote(parsed.username or ''),
         'PGPASSWORD':unquote(parsed.password or '')}
    if query.get('sslmode'): env['PGSSLMODE']=query['sslmode'][0]
    if container:
        # Local test container uses its internal port. Password is inherited by
        # name, never inserted in argv, log output or the backup manifest.
        env['PGHOST']='127.0.0.1';env['PGPORT']='5432'
        for key in ('DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH'): env.pop(key,None)
        command=['docker','--host=unix:///var/run/docker.sock','exec','-i']
        for key in ('PGHOST','PGPORT','PGDATABASE','PGUSER','PGPASSWORD','PGSSLMODE'):
            if key in env: command+=['--env',key]
        return command+[container,program],env
    return [program],env


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as file:
        while chunk:=file.read(1024**2): h.update(chunk)
    return h.hexdigest()


@measured('artifact_verification')
def verify(directory):
    root=Path(directory).resolve();manifest=json.loads((root/'manifest.json').read_text())
    if manifest.get('version')!=1: raise ValueError('Unsupported backup manifest')
    for item in [manifest['database'],*manifest['objects']]:
        path=(root/item['file']).resolve()
        if not path.is_relative_to(root) or not path.is_file(): raise ValueError('Missing or unsafe backup file')
        if path.stat().st_size!=item['size'] or digest(path)!=item['sha256']: raise ValueError('Backup checksum mismatch')
    return manifest


def backup(directory, *, quiesced=False, container=None):
    if not quiesced: raise ValueError('Stop writers and pass --quiesced for a consistent backup')
    root=Path(directory);root.mkdir(parents=True,exist_ok=True)
    if any(root.iterdir()): raise ValueError('Backup directory must be empty')
    root.chmod(0o700);(root/'objects').mkdir(mode=0o700)
    manifest={'version':1,'snapshot_id':uuid4().hex,'created_at':datetime.now(timezone.utc).isoformat(),
              'source_database':database_identity(),'source_bucket':blobs.bucket(),
              'source_endpoint':os.environ.get('PRISM_S3_ENDPOINT',''),'objects':[]}
    with psycopg.connect(os.environ['PRISM_DATABASE_URL'],row_factory=psycopg.rows.dict_row) as conn:
        # Match the GC lock order. Keep both locks through the object copy.
        conn.execute("SET LOCAL lock_timeout='5s'")
        conn.execute('SELECT pg_advisory_xact_lock(74213179)')
        conn.execute('SELECT pg_advisory_xact_lock(74213177)')
        names=database_tables(conn)
        for name in names: conn.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE').format(sql.Identifier(name)))
        active=conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status IN ('queued','running')").fetchone()['n']
        if active: raise ValueError('Backup requires no queued or running jobs; drain or cancel first')
        if 'prism_upload_sessions' in names:
            if conn.execute("SELECT count(*) AS n FROM prism_upload_sessions WHERE status='open'").fetchone()['n']:
                raise ValueError('Backup requires direct upload sessions to complete or abort')
        with phase('metadata_inventory'):
            manifest['metadata_inventory'],references=inventory(conn)
            manifest['referenced_objects']=len(references)
        dump=root/'database.dump';command,env=pg_command('pg_dump',container)
        with phase('database_dump'), dump.open('wb') as output:
            result=subprocess.run(command+['--format=custom','--no-owner','--no-acl'],env=env,stdout=output,stderr=subprocess.PIPE)
            if result.returncode: raise RuntimeError('pg_dump failed; check connection/client compatibility')
        dump.chmod(0o600)
        manifest['database']={'file':'database.dump','size':dump.stat().st_size,'sha256':digest(dump)}
        with phase('object_backup'):
            client=blobs.client()
            for page in client.get_paginator('list_objects_v2').paginate(Bucket=blobs.bucket(),Prefix='workspaces/'):
                for item in page.get('Contents',[]):
                    head=client.head_object(Bucket=blobs.bucket(),Key=item['Key'])
                    args={'Bucket':blobs.bucket(),'Key':item['Key'],'IfMatch':head['ETag']}
                    if head.get('VersionId'): args['VersionId']=head['VersionId']
                    response=client.get_object(**args)
                    filename='objects/'+hashlib.sha256(item['Key'].encode()).hexdigest()
                    path=root/filename
                    try:
                        with path.open('wb') as output:
                            for chunk in response['Body'].iter_chunks(1024**2): output.write(chunk)
                    finally: response['Body'].close()
                    path.chmod(0o600)
                    manifest['objects'].append({'key':item['Key'],'file':filename,'size':path.stat().st_size,
                        'sha256':digest(path),'etag':head['ETag'],'version':head.get('VersionId'),
                        'metadata':head.get('Metadata',{}),'content_type':head.get('ContentType','application/octet-stream')})
        if references-{item['key'] for item in manifest['objects']}:
            raise ValueError('Source metadata references missing backup objects')
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2));(root/'manifest.json').chmod(0o600)
    verify(root)
    return {'snapshot_id':manifest['snapshot_id'],'objects':len(manifest['objects']),'database_bytes':manifest['database']['size']}


def restore(directory, *, confirm_empty_target=False, container=None):
    if not confirm_empty_target: raise ValueError('Restore requires --confirm-empty-target')
    root=Path(directory);manifest=verify(root)
    assert_isolated(manifest)
    with psycopg.connect(os.environ['PRISM_DATABASE_URL']) as conn:
        if conn.execute("SELECT 1 FROM pg_tables WHERE schemaname='public' LIMIT 1").fetchone(): raise ValueError('Target database is not empty')
    client=blobs.client()
    if client.list_objects_v2(Bucket=blobs.bucket(),MaxKeys=1).get('KeyCount',0): raise ValueError('Target bucket is not empty')
    # Restore objects first, then metadata. S3 VersionIds/ETags may differ after
    # copying; rewrite only exact object descriptor references after restore.
    replacements={}
    with phase('object_restore'):
        for item in manifest['objects']:
            with (root/item['file']).open('rb') as body:
                client.put_object(Bucket=blobs.bucket(),Key=item['key'],Body=body,Metadata=item['metadata'],ContentType=item['content_type'])
            head=client.head_object(Bucket=blobs.bucket(),Key=item['key'])
            replacements[item['key']]={'etag':head['ETag'],'version':head.get('VersionId'),'size':head['ContentLength'],'sha256':item['sha256']}
    command,env=pg_command('pg_restore',container)
    with phase('database_restore'), (root/manifest['database']['file']).open('rb') as source:
        result=subprocess.run(command+['--no-owner','--no-acl','--exit-on-error','--dbname',env['PGDATABASE']],env=env,stdin=source,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if result.returncode:
            raise RuntimeError('pg_restore failed; target is partially restored and must not receive traffic')
    with phase('descriptor_reconciliation'):
        with psycopg.connect(os.environ['PRISM_DATABASE_URL'],row_factory=psycopg.rows.dict_row) as conn:
            # Update JSONB descriptors generically; primitives/artifact signatures are
            # untouched. Models use dataset IDs rather than embedding S3 descriptors.
            columns=conn.execute("SELECT table_name,column_name,data_type FROM information_schema.columns WHERE table_schema='public' AND table_name LIKE 'prism_%' AND (data_type IN ('jsonb','json') OR (data_type='text' AND column_name IN ('settings','state','request','reply','definition','payload','result','detail','snapshot','content','widgets')))").fetchall()
            def rewrite(value):
                if isinstance(value,str) and value[:1] in {'{','['}:
                    try:
                        parsed=json.loads(value);changed=rewrite(parsed)
                        return json.dumps(changed,ensure_ascii=False) if changed!=parsed else value
                    except ValueError:pass
                if isinstance(value,list): return [rewrite(v) for v in value]
                if isinstance(value,dict):
                    mapped={key:rewrite(v) for key,v in value.items()}
                    if isinstance(value.get('key'),str) and value['key'] in replacements and 'etag' in value: mapped.update(replacements[value['key']])
                    return mapped
                return value
            from psycopg.types.json import Jsonb
            for column in columns:
                table=sql.Identifier(column['table_name']);field=sql.Identifier(column['column_name'])
                for row in conn.execute(sql.SQL('SELECT ctid::text AS rid,{} AS value FROM {} WHERE {} IS NOT NULL').format(field,table,field)):
                    changed=rewrite(row['value'])
                    if changed!=row['value']:
                        conn.execute(sql.SQL('UPDATE {} SET {}=%s WHERE ctid=%s::tid').format(table,field),(changed if column['data_type']=='text' else Jsonb(changed),row['rid']))
    return {'restored_objects':len(replacements),'status':'restored; validate application before reopening traffic'}


def key_checks(conn, names):
    """Verify stored signatures/ciphertexts without returning plaintext or key data."""
    from cryptography.fernet import Fernet
    checks=[]
    if 'prism_models' in names:
        from app.models import canonical, checked_artifact
        count=failed=0
        key=os.environ.get('PRISM_MODEL_SIGNING_KEY','').encode()
        for row in conn.execute('SELECT workspace,id,artifact,digest,signature FROM prism_models'):
            count+=1
            if len(key)<32: continue
            try:
                payload=canonical(row['artifact'])
                expected=hmac.new(key,canonical({'workspace':row['workspace'],'id':row['id'],'artifact':row['artifact']}),hashlib.sha256).hexdigest()
                if not hmac.compare_digest(hashlib.sha256(payload).hexdigest(),row['digest']) or not hmac.compare_digest(expected,row['signature']):
                    raise ValueError('Model authentication mismatch')
                checked_artifact(row['artifact'])
            except Exception: failed+=1
        checks.append({'check':'model_signatures','status':'not_applicable' if not count else 'blocked' if len(key)<32 else 'failed' if failed else 'passed',
                       'checked':count if len(key)>=32 else 0,'failed':failed})
    for table, key in (
        ('prism_ai_models',os.environ.get('PRISM_AI_ENCRYPTION_KEY')),
        ('prism_connections',os.environ.get('PRISM_CONNECTOR_ENCRYPTION_KEY') or os.environ.get('PRISM_AI_ENCRYPTION_KEY')),
        ('prism_smtp',os.environ.get('PRISM_SMTP_ENCRYPTION_KEY')),
    ):
        if table not in names: continue
        try: cipher=Fernet(key.encode()) if key else None
        except ValueError: cipher=None
        count=failed=0
        for row in conn.execute(sql.SQL("SELECT credential FROM {} WHERE credential<>''").format(sql.Identifier(table))):
            count+=1
            if cipher is None: continue
            try: cipher.decrypt(row['credential'].encode())
            except Exception: failed+=1
        checks.append({'check':table+'_key','status':'not_applicable' if not count else 'blocked' if cipher is None else 'failed' if failed else 'passed',
                       'checked':count if cipher else 0,'failed':failed})
    return checks


def asset_reference_checks(conn,names):
    checked=missing=0
    def dataset_exists(workspace, identifier):
        if 'prism_datasets' not in names:return False
        return bool(conn.execute('SELECT 1 FROM prism_datasets WHERE workspace=%s AND id=%s',(workspace,identifier)).fetchone())
    if 'prism_dashboards' in names:
        for row in conn.execute('SELECT workspace,widgets FROM prism_dashboards'):
            for widget in row['widgets']:
                identifier=widget.get('datasetId')
                if identifier:
                    checked+=1;missing+=not dataset_exists(row['workspace'],identifier)
    if 'prism_models' in names:
        for row in conn.execute('SELECT workspace,artifact FROM prism_models'):
            for key in ('source_dataset_id','source_snapshot_dataset_id','output_dataset_id'):
                identifier=row['artifact'].get(key)
                if identifier:
                    checked+=1;missing+=not dataset_exists(row['workspace'],identifier)
    if 'prism_board_access' in names and 'prism_dashboards' in names:
        value=conn.execute('SELECT count(*) AS n FROM prism_board_access a LEFT JOIN prism_dashboards d ON d.workspace=a.workspace AND d.id=a.board_id WHERE d.id IS NULL').fetchone()['n']
        missing+=value
    return {'check':'asset_references','status':'failed' if missing else 'passed','checked_dataset_references':checked,'missing':missing}


def access_grant_check(current, baseline):
    grant_tables = {'prism_board_access', 'prism_board_members', 'prism_board_guests',
                    'prism_shared_jobs', 'prism_user_access'}
    names = grant_tables & (set(current) | set(baseline or {}))
    changed = sum(current.get(name) != (baseline or {}).get(name) for name in names)
    return {'check': 'access_grants',
            'status': 'blocked' if baseline is None else 'failed' if changed else 'passed',
            'tables': len(names), 'mismatched_tables': changed if baseline is not None else 0}


def validate_restored(directory):
    """Read-only verification in isolated targets; no model inference or outbound calls."""
    manifest=verify(directory)
    assert_isolated(manifest)
    checks=[];client=blobs.client();copied={item['key']:item for item in manifest['objects']};heads={}
    with phase('restored_object_checksums') as object_phase:
        failed=0;verified_bytes=0
        for item in copied.values():
            try:
                head=client.head_object(Bucket=blobs.bucket(),Key=item['key'])
                heads[item['key']]=head
                args={'Bucket':blobs.bucket(),'Key':item['key'],'IfMatch':head['ETag']}
                if head.get('VersionId'):args['VersionId']=head['VersionId']
                response=client.get_object(**args);digestor=hashlib.sha256();size=0
                try:
                    for chunk in response['Body'].iter_chunks(1024**2):digestor.update(chunk);size+=len(chunk)
                finally:response['Body'].close()
                if size!=item['size'] or digestor.hexdigest()!=item['sha256']:failed+=1
                else:verified_bytes+=size
            except Exception: failed+=1
        checks.append({'check':'restored_object_checksums','status':'failed' if failed else 'passed',
                       'checked':len(copied),'failed':failed,'verified_bytes':verified_bytes})
        object_phase['status']=checks[-1]['status']
    with phase('restored_database_checks') as database_phase:
        first_database_check=len(checks)
        with psycopg.connect(os.environ['PRISM_DATABASE_URL'],row_factory=psycopg.rows.dict_row) as conn:
            conn.execute('SET TRANSACTION READ ONLY')
            conn.execute("SET LOCAL statement_timeout='120s'")
            bindings={'checked':0,'failed':0}
            def check_descriptor(value):
                bindings['checked']+=1
                head=heads.get(value['key']);item=copied.get(value['key'])
                valid=bool(head and item and value['etag']==head['ETag'])
                if valid:
                    valid=all(key not in value or value[key]==expected for key,expected in (
                        ('version',head.get('VersionId')),('size',head['ContentLength']),('sha256',item['sha256'])))
                if not valid:bindings['failed']+=1
            current,references=inventory(conn,check_descriptor)
            baseline=manifest.get('metadata_inventory')
            mismatches=sum(current.get(name)!=value for name,value in (baseline or {}).items())+len(set(current)-set(baseline or {}))
            checks.append({'check':'database_inventory','status':'blocked' if baseline is None else 'failed' if mismatches else 'passed',
                           'tables':len(current),'mismatched_tables':mismatches if baseline is not None else 0})
            checks.append(access_grant_check(current, baseline))
            missing=references-set(copied)
            checks.append({'check':'database_object_references','status':'failed' if missing else 'passed',
                           'references':len(references),'missing':len(missing)})
            checks.append({'check':'object_descriptor_bindings','status':'failed' if bindings['failed'] else 'passed',**bindings})
            required={name for name,_ in db.migration_registry()}
            applied={row['name'] for row in conn.execute('SELECT name FROM prism_migrations')} if 'prism_migrations' in current else set()
            version=conn.execute('SELECT version FROM prism_schema WHERE version=3').fetchone() if 'prism_schema' in current else None
            checks.append({'check':'migration_readiness','status':'passed' if version and required<=applied else 'failed',
                           'missing_migrations':len(required-applied)})
            checks.append(asset_reference_checks(conn,set(current)))
            checks.extend(key_checks(conn,set(current)))
        database_phase['status']='failed' if any(c['status']=='failed' for c in checks[first_database_check:]) else 'blocked' if any(c['status']=='blocked' for c in checks[first_database_check:]) else 'passed'
    status='failed' if any(c['status']=='failed' for c in checks) else 'blocked' if any(c['status']=='blocked' for c in checks) else 'passed'
    return {'snapshot_id':manifest.get('snapshot_id'),'status':status,'checks':checks,'scope':'Metadata row counts/content fingerprints, object bytes/references, migration markers and stored-key authentication. No traffic, user authorization probes, inference or online/PITR.'}


def record_operation(record, directory, limit=100):
    """Private bounded history plus atomic latest/success/failure pointers."""
    from filelock import FileLock
    if not 1<=limit<=10000:raise ValueError('Record limit must be between 1 and 10000')
    root=Path(directory);root.mkdir(parents=True,exist_ok=True,mode=0o700);root.chmod(0o700)
    def write(name,value):
        temporary=root/('.'+uuid4().hex+'.tmp')
        try:
            fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w') as stream:
                json.dump(value,stream,indent=2);stream.flush();os.fsync(stream.fileno())
            temporary.replace(root/name)
        finally:temporary.unlink(missing_ok=True)
    with FileLock(str(root/'.records.lock')):
        write(record['id']+'.json',record)
        write('latest-'+record['action']+'.json',record)
        if record['status'] in {'passed','failed','blocked','cancelled'}:
            suffix='success' if record['status']=='passed' else 'failure'
            write('last-'+suffix+'-'+record['action']+'.json',record)
        history=[]
        for path in root.glob('*.json'):
            if len(path.stem)!=32 or any(char not in '0123456789abcdef' for char in path.stem):continue
            try:
                value=json.loads(path.read_text())
                if value.get('version')==1 and value.get('id')==path.stem and value.get('scope')==record['scope']:
                    history.append(path)
            except (OSError,ValueError,AttributeError):continue
        for path in sorted(history,key=lambda item:item.stat().st_mtime,reverse=True)[limit:]:path.unlink()


def run_operation(action,directory,*,quiesced=False,confirm_empty_target=False,container=None,record_directory=None,record_limit=100):
    root=Path(directory).resolve()
    records=Path(record_directory).resolve() if record_directory else root.parent/'.prism-recovery-records'
    if records==root or records.is_relative_to(root):raise ValueError('Validation records must be outside the backup directory')
    if not 1<=record_limit<=10000:raise ValueError('Record limit must be between 1 and 10000')
    report={'version':1,'id':uuid4().hex,'action':action,'started_at':datetime.now(timezone.utc).isoformat(),
            'snapshot_ref':hashlib.sha256(str(root).encode()).hexdigest()[:24],
            'status':'running','phases':[],'scope':'Quiesced backup or isolated restore rehearsal; not online backup/PITR or service RPO/RTO certification.'}
    started=time.monotonic();token=_REPORT.set(report)
    try:
        if action=='backup':result=backup(root,quiesced=quiesced,container=container)
        elif action=='verify':
            manifest=verify(root)
            result={'snapshot_id':manifest.get('snapshot_id'),'verified_objects':len(manifest['objects'])}
        elif action=='restore':result=restore(root,confirm_empty_target=confirm_empty_target,container=container)
        elif action=='rehearse':
            restore(root,confirm_empty_target=confirm_empty_target,container=container)
            result=validate_restored(root)
        elif action=='validate':result=validate_restored(root)
        else:raise ValueError('Unsupported recovery action')
        report['result']=result
        report['status']=result.get('status') if result.get('status') in {'failed','blocked'} else 'passed'
        if action in {'rehearse','validate'}:
            stamp=json.loads((root/'manifest.json').read_text()).get('created_at')
            try:report['snapshot_age_seconds']=max(0,round((datetime.now(timezone.utc)-datetime.fromisoformat(stamp)).total_seconds(),3))
            except (TypeError,ValueError):pass
    except Exception as exc:
        report['status']='failed'
        safe_errors={
            'Stop writers and pass --quiesced for a consistent backup':('writers_not_quiesced','Stop all writers and explicitly confirm the quiesced backup window.'),
            'Backup directory must be empty':('backup_directory_not_empty','Choose a new empty backup directory.'),
            'Restore requires --confirm-empty-target':('empty_target_confirmation_required','Confirm that the isolated restore target is empty.'),
            'Refusing to restore into the source database':('source_target_rejected','Use an isolated database, different from the backup source.'),
            'Refusing to restore into the source bucket':('source_target_rejected','Use an isolated bucket, different from the backup source.'),
            'Target database is not empty':('target_not_empty','Choose a new empty database; existing targets are not overwritten.'),
            'Target bucket is not empty':('target_not_empty','Choose a new empty bucket; existing targets are not overwritten.'),
            'Backup checksum mismatch':('backup_integrity_failed','Backup bytes do not match the recorded checksum or size.'),
            'Missing or unsafe backup file':('backup_integrity_failed','A required backup file is missing or outside the backup directory.'),
            'Source metadata references missing backup objects':('source_references_incomplete','Source metadata references objects absent from the backup copy.'),
        }
        code,detail=safe_errors.get(str(exc),(type(exc).__name__,'Recovery operation failed. Inspect the selected backup/target privately; raw errors and configuration are not recorded.'))
        report['error_code']=code;report['detail']=detail
    except KeyboardInterrupt:
        report['status']='cancelled'
        report['detail']='Operation interrupted; a restore target may be partial and must remain offline.'
    finally:
        _REPORT.reset(token)
        report['finished_at']=datetime.now(timezone.utc).isoformat()
        report['elapsed_seconds']=round(time.monotonic()-started,6)
        if action in {'restore','rehearse'}:
            report['traffic_reopen_approved']=False
            report['target_may_be_partial']=report['status']!='passed'
        record_operation(report,records,record_limit)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['backup','verify','restore','rehearse','validate'])
    parser.add_argument('directory')
    parser.add_argument('--quiesced',action='store_true')
    parser.add_argument('--confirm-empty-target',action='store_true')
    parser.add_argument('--pg-container',help='Local test PostgreSQL container containing pg_dump/pg_restore')
    parser.add_argument('--record-directory',help='Private operation records outside the backup; default sibling .prism-recovery-records')
    parser.add_argument('--record-limit',type=int,default=100,help='Recent operation records to retain (1–10000); latest/success/failure summaries remain.')
    args=parser.parse_args()
    try:
        value=run_operation(args.action,args.directory,quiesced=args.quiesced,confirm_empty_target=args.confirm_empty_target,
                            container=args.pg_container,record_directory=args.record_directory,record_limit=args.record_limit)
    except Exception:
        value={'action':args.action,'status':'failed','detail':'Operation record could not be written. No success is asserted; inspect permissions privately.'}
    print(json.dumps(value))
    return {'passed':0,'failed':1,'blocked':2,'cancelled':130}[value['status']]


if __name__=='__main__': raise SystemExit(main())
