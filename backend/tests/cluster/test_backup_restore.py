"""Opt-in PostgreSQL/S3 roundtrip into dedicated disposable databases/buckets."""
import importlib.util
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


def test_backup_restore_roundtrip_to_empty_isolated_targets(cluster,tmp_path,monkeypatch):
    if os.environ.get('PRISM_RUN_BACKUP_TESTS')!='1': pytest.skip('Set PRISM_RUN_BACKUP_TESTS=1 for disposable database restore')
    root=Path(__file__).resolve().parents[3]
    spec=importlib.util.spec_from_file_location('backup_restore',root/'tools/backup_restore.py')
    tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)
    original=os.environ['PRISM_DATABASE_URL'];parsed=urlsplit(original)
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
        directory=tmp_path/'snapshot'
        assert tool.backup(directory,quiesced=True,container='prism-test-postgres')['objects']==1
        assert len(tool.verify(directory)['objects'])==1
        with pytest.raises(ValueError,match='source database'): tool.restore(directory,confirm_empty_target=True,container='prism-test-postgres')
        monkeypatch.setenv('PRISM_DATABASE_URL',urls[1]);monkeypatch.setenv('PRISM_S3_BUCKET',buckets[1])
        assert tool.restore(directory,confirm_empty_target=True,container='prism-test-postgres')['restored_objects']==1
        with psycopg.connect(urls[1]) as conn:
            assert conn.execute("SELECT name FROM prism_dashboards WHERE id='board'").fetchone()[0]=='Restored board'
            restored=conn.execute("SELECT result FROM prism_jobs WHERE id='backup-job'").fetchone()[0]['export']['object']
        assert restored['etag']==client.head_object(Bucket=buckets[1],Key=key)['ETag']
        response=client.get_object(Bucket=buckets[1],Key=key)
        assert response['Body'].read()==b'[{"value":42}]';response['Body'].close()
        with pytest.raises(ValueError,match='not empty'): tool.restore(directory,confirm_empty_target=True,container='prism-test-postgres')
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
