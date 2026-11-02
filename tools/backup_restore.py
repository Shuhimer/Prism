"""Quiesced PostgreSQL + S3 backup, integrity verification and empty-target restore.

Use the configured PRISM_DATABASE_URL/S3 environment. Never prints credentials.
External uploads, API, dispatcher and workers must be stopped for the backup
window; metadata locks additionally prevent concurrent service database writes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit, unquote, parse_qs
from datetime import datetime, timezone
import psycopg
from psycopg import sql
from app.cluster import blobs, maintenance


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
    manifest={'version':1,'created_at':datetime.now(timezone.utc).isoformat(),
              'source_database':database_identity(),'source_bucket':blobs.bucket(),
              'source_endpoint':os.environ.get('PRISM_S3_ENDPOINT',''),'objects':[]}
    with psycopg.connect(os.environ['PRISM_DATABASE_URL'],row_factory=psycopg.rows.dict_row) as conn:
        names=maintenance.tables(conn)
        for name in names: conn.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE').format(sql.Identifier(name)))
        active=conn.execute("SELECT count(*) AS n FROM prism_jobs WHERE status IN ('queued','running')").fetchone()['n']
        if active: raise ValueError('Backup requires no queued or running jobs; drain or cancel first')
        if 'prism_upload_sessions' in names:
            if conn.execute("SELECT count(*) AS n FROM prism_upload_sessions WHERE status='open'").fetchone()['n']:
                raise ValueError('Backup requires direct upload sessions to complete or abort')
        dump=root/'database.dump';command,env=pg_command('pg_dump',container)
        with dump.open('wb') as output:
            result=subprocess.run(command+['--format=custom','--no-owner','--no-acl'],env=env,stdout=output,stderr=subprocess.PIPE)
        if result.returncode: raise RuntimeError('pg_dump failed; check connection/client compatibility')
        dump.chmod(0o600)
        manifest['database']={'file':'database.dump','size':dump.stat().st_size,'sha256':digest(dump)}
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
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2));(root/'manifest.json').chmod(0o600)
    verify(root)
    return {'objects':len(manifest['objects']),'database_bytes':manifest['database']['size']}


def restore(directory, *, confirm_empty_target=False, container=None):
    if not confirm_empty_target: raise ValueError('Restore requires --confirm-empty-target')
    root=Path(directory);manifest=verify(root)
    if database_identity()==manifest['source_database']: raise ValueError('Refusing to restore into the source database')
    if blobs.bucket()==manifest['source_bucket'] and os.environ.get('PRISM_S3_ENDPOINT','')==manifest['source_endpoint']:
        raise ValueError('Refusing to restore into the source bucket')
    with psycopg.connect(os.environ['PRISM_DATABASE_URL']) as conn:
        if conn.execute("SELECT 1 FROM pg_tables WHERE schemaname='public' LIMIT 1").fetchone(): raise ValueError('Target database is not empty')
    client=blobs.client()
    if client.list_objects_v2(Bucket=blobs.bucket(),MaxKeys=1).get('KeyCount',0): raise ValueError('Target bucket is not empty')
    # Restore objects first, then metadata. S3 VersionIds/ETags may differ after
    # copying; rewrite only exact object descriptor references after restore.
    replacements={}
    for item in manifest['objects']:
        with (root/item['file']).open('rb') as body:
            client.put_object(Bucket=blobs.bucket(),Key=item['key'],Body=body,Metadata=item['metadata'],ContentType=item['content_type'])
        head=client.head_object(Bucket=blobs.bucket(),Key=item['key'])
        replacements[item['key']]={'etag':head['ETag'],'version':head.get('VersionId'),'size':head['ContentLength'],'sha256':item['sha256']}
    command,env=pg_command('pg_restore',container)
    with (root/manifest['database']['file']).open('rb') as source:
        result=subprocess.run(command+['--no-owner','--no-acl','--exit-on-error','--dbname',env['PGDATABASE']],env=env,stdin=source,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    if result.returncode:
        detail=result.stderr.decode(errors='replace')[:1000]
        if env.get('PGPASSWORD'): detail=detail.replace(env['PGPASSWORD'],'[redacted]')
        raise RuntimeError('pg_restore failed; target is partially restored and must not receive traffic: '+detail)
    with psycopg.connect(os.environ['PRISM_DATABASE_URL'],row_factory=psycopg.rows.dict_row) as conn:
        # Update JSONB descriptors generically; primitives/artifact signatures are
        # untouched. Models use dataset IDs rather than embedding S3 descriptors.
        columns=conn.execute("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema='public' AND table_name LIKE 'prism_%' AND data_type='jsonb'").fetchall()
        def rewrite(value):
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
                    conn.execute(sql.SQL('UPDATE {} SET {}=%s WHERE ctid=%s::tid').format(table,field),(Jsonb(changed),row['rid']))
    return {'restored_objects':len(replacements),'status':'restored; validate application before reopening traffic'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['backup','verify','restore'])
    parser.add_argument('directory')
    parser.add_argument('--quiesced',action='store_true')
    parser.add_argument('--confirm-empty-target',action='store_true')
    parser.add_argument('--pg-container',help='Local test PostgreSQL container containing pg_dump/pg_restore')
    args=parser.parse_args()
    if args.action=='backup': value=backup(args.directory,quiesced=args.quiesced,container=args.pg_container)
    elif args.action=='restore': value=restore(args.directory,confirm_empty_target=args.confirm_empty_target,container=args.pg_container)
    else: value={'verified_objects':len(verify(args.directory)['objects'])}
    print(json.dumps(value))


if __name__=='__main__': main()
