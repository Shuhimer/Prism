"""Opt-in PostgreSQL/S3 roundtrip into dedicated disposable databases/buckets."""
import importlib.util
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
import pytest
from app.cluster import db,blobs
from app.cluster.context import scope


@pytest.fixture
def backup_infra(request,monkeypatch):
    if os.environ.get('PRISM_TEST_DATABASE_URL'):
        monkeypatch.setenv('PRISM_DATABASE_URL',os.environ['PRISM_TEST_DATABASE_URL'])
        monkeypatch.setenv('DATA_VIZ_MODE','cluster')
        blobs.client.cache_clear()
        yield
        blobs.client.cache_clear()
    else:
        request.getfixturevalue('cluster')
        yield


def test_backup_restore_roundtrip_to_empty_isolated_targets(backup_infra,tmp_path,monkeypatch):
    if os.environ.get('PRISM_RUN_BACKUP_TESTS')!='1': pytest.skip('Set PRISM_RUN_BACKUP_TESTS=1 for disposable database restore')
    root=Path(__file__).resolve().parents[3]
    spec=importlib.util.spec_from_file_location('backup_restore',root/'tools/backup_restore.py')
    tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)
    original=os.environ['PRISM_DATABASE_URL'];parsed=urlsplit(original)
    container=os.environ.get('PRISM_TEST_PG_CONTAINER','prism-test-postgres')
    names=['prism_backup_'+uuid4().hex,'prism_restore_'+uuid4().hex]
    buckets=['prism-backup-'+uuid4().hex,'prism-restore-'+uuid4().hex]
    client=blobs.client()
    urls=[urlunsplit(parsed._replace(path='/'+name)) for name in names]
    with psycopg.connect(original,autocommit=True) as admin:
        for name in names: admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        for bucket in buckets: client.create_bucket(Bucket=bucket)
        with scope('operator','backup-workspace'): key=blobs.prefix()+'data/immutable.json'
        client.put_object(Bucket=buckets[0],Key=key,Body=b'[{"value":42}]')
        head=client.head_object(Bucket=buckets[0],Key=key)
        descriptor={'key':key,'etag':head['ETag'],'size':head['ContentLength'],'version':head.get('VersionId')}
        with psycopg.connect(urls[0]) as conn:
            conn.execute(db.SCHEMA)
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,result) VALUES ('backup-job','backup-workspace','operator','export','{}','backup','succeeded',%s)",(Jsonb({'export':{'object':descriptor}}),))
            conn.execute("INSERT INTO prism_dashboards(workspace,id,name,widgets,actor) VALUES ('backup-workspace','board','Restored board','[]','operator')")
        monkeypatch.setenv('PRISM_DATABASE_URL',urls[0]);monkeypatch.setenv('PRISM_S3_BUCKET',buckets[0])
        @contextmanager
        def source_connection():
            with psycopg.connect(urls[0],row_factory=psycopg.rows.dict_row) as conn:yield conn
        with monkeypatch.context() as patch:
            patch.setattr(db,'connection',source_connection)
            db.migrate()
        from cryptography.fernet import Fernet
        from app.models import canonical
        signing='disposable-recovery-signing-key-'*2
        encryption=Fernet.generate_key()
        monkeypatch.setenv('PRISM_MODEL_SIGNING_KEY',signing)
        monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY',encryption.decode())
        monkeypatch.setenv('PRISM_CONNECTOR_ENCRYPTION_KEY',encryption.decode())
        credential=Fernet(encryption).encrypt(b'DISPOSABLE_TOKEN_NEVER_REPORT').decode()
        artifact={'schema_version':1,'method':'regression','features':['x'],'parameters':{'coefficients':[2.0],'intercept':1.0},
                  'source_dataset_id':'source','source_snapshot_dataset_id':'source','output_dataset_id':'output'}
        signature=hmac.new(signing.encode(),canonical({'workspace':'backup-workspace','id':'model','artifact':artifact}),hashlib.sha256).hexdigest()
        with psycopg.connect(urls[0]) as conn:
            for identifier in ('source','output'):
                conn.execute("INSERT INTO prism_datasets(workspace,id,name,definition,published,actor,origin_job,fence) VALUES ('backup-workspace',%s,'data',%s,TRUE,'operator','backup-job',1)",(identifier,Jsonb({'object':descriptor})))
            conn.execute("INSERT INTO prism_models(workspace,id,name,artifact,digest,signature,origin_job,fence) VALUES ('backup-workspace','model','model',%s,%s,%s,'backup-job',1)",(Jsonb(artifact),hashlib.sha256(canonical(artifact)).hexdigest(),signature))
            conn.execute("INSERT INTO prism_ai_models VALUES ('ai','backup-workspace','operator','personal','{}',%s,'created','updated')",(credential,))
            conn.execute("INSERT INTO prism_connections VALUES ('backup-workspace','connection','sqlite',%s,%s,1,60,1,'updated')",(json.dumps({'_database_file':descriptor}),credential))
            conn.execute("INSERT INTO prism_board_members VALUES ('backup-workspace','board','viewer','viewer')")
        directory=tmp_path/'snapshot'
        record=tool.run_operation('backup',directory,quiesced=True,container=container)
        assert record['status']=='passed' and record['result']['objects']==1
        assert len(tool.verify(directory)['objects'])==1
        with pytest.raises(ValueError,match='source database'): tool.restore(directory,confirm_empty_target=True,container=container)
        monkeypatch.setenv('PRISM_DATABASE_URL',urls[1]);monkeypatch.setenv('PRISM_S3_BUCKET',buckets[1])
        rehearsal=tool.run_operation('rehearse',directory,confirm_empty_target=True,container=container)
        assert rehearsal['status']=='passed',rehearsal
        assert not rehearsal['traffic_reopen_approved']
        checks={item['check']:item for item in rehearsal['result']['checks']}
        assert checks['database_inventory']['status']==checks['migration_readiness']['status']=='passed'
        assert checks['access_grants']['status']=='passed'
        assert checks['asset_references']['checked_dataset_references']==3
        assert checks['model_signatures']['checked']==1
        assert checks['prism_ai_models_key']['checked']==checks['prism_connections_key']['checked']==1
        assert 'DISPOSABLE_TOKEN_NEVER_REPORT' not in json.dumps(rehearsal)
        with psycopg.connect(urls[1]) as conn:
            assert conn.execute("SELECT name FROM prism_dashboards WHERE id='board'").fetchone()[0]=='Restored board'
            assert conn.execute("SELECT role FROM prism_board_members WHERE subject='viewer'").fetchone()[0]=='viewer'
            restored=conn.execute("SELECT result FROM prism_jobs WHERE id='backup-job'").fetchone()[0]['export']['object']
        assert restored['etag']==client.head_object(Bucket=buckets[1],Key=key)['ETag']
        with psycopg.connect(urls[1]) as conn:
            connection=json.loads(conn.execute("SELECT settings FROM prism_connections WHERE alias='connection'").fetchone()[0])
        assert connection['_database_file']['etag']==restored['etag']
        response=client.get_object(Bucket=buckets[1],Key=key)
        assert response['Body'].read()==b'[{"value":42}]';response['Body'].close()
        with pytest.raises(ValueError,match='not empty'): tool.restore(directory,confirm_empty_target=True,container=container)
        with monkeypatch.context() as patch:
            patch.setenv('PRISM_MODEL_SIGNING_KEY','wrong-disposable-signing-key-'*2)
            failed=tool.run_operation('validate',directory)
            assert failed['status']=='failed'
            assert next(c for c in failed['result']['checks'] if c['check']=='model_signatures')['failed']==1
        with psycopg.connect(urls[1]) as conn:
            conn.execute("UPDATE prism_jobs SET result=jsonb_set(result,'{export,object,size}','999'::jsonb) WHERE id='backup-job'")
        failed=tool.run_operation('validate',directory)
        assert next(c for c in failed['result']['checks'] if c['check']=='object_descriptor_bindings')['failed']==1
        assert next(c for c in failed['result']['checks'] if c['check']=='database_inventory')['status']=='passed'
        client.put_object(Bucket=buckets[1],Key=key,Body=b'corrupted')
        failed=tool.run_operation('validate',directory)
        assert next(c for c in failed['result']['checks'] if c['check']=='restored_object_checksums')['failed']==1
        manifest=tool.verify(directory)
        (directory/manifest['objects'][0]['file']).write_bytes(b'tampered')
        with pytest.raises(ValueError,match='checksum'): tool.verify(directory)
    finally:
        for bucket in buckets:
            for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket):
                for item in page.get('Contents',[]): client.delete_object(Bucket=bucket,Key=item['Key'])
            client.delete_bucket(Bucket=bucket)
        with psycopg.connect(original,autocommit=True) as admin:
            for name in names: admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
