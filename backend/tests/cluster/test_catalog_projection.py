"""PostgreSQL list endpoints project the fields needed by the API."""
import json
from contextlib import contextmanager
import pytest
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from app.cluster import db, repository
from app.cluster.context import scope
from app.features.datasets import service as datasets_service
from ..support.cluster_database import database


def test_catalog_projection_bounds_profile_transfer(database, monkeypatch):
    with scope('alice', 'team'), db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status) VALUES ('catalog-origin','team','alice','demo','{}','catalog','succeeded')")
        profile={'rows':100000000,'columns':[{'name':f'column_{i}'} for i in range(300)],'preview':[{'large':'x'*1000000}]}
        for workspace,identifier,published in [('team','visible',True),('team','pending',False),('other','private',True)]:
            conn.execute("INSERT INTO prism_datasets(workspace,id,name,definition,profile,published,actor,origin_job,fence) VALUES (%s,%s,'wide',%s,%s,%s,'alice','catalog-origin',1)",
                         (workspace,identifier,Jsonb({'kind':'file','path':'private.parquet'}),Jsonb(profile),published))
    original=db.connection
    transferred=[]
    @contextmanager
    def tracked_connection():
        with original() as conn:
            class Connection:
                def execute(self,*args,**kwargs):
                    cursor=conn.execute(*args,**kwargs)
                    class Cursor:
                        def fetchall(self):
                            rows=cursor.fetchall()
                            transferred.append(len(json.dumps(rows,default=str)))
                            return rows
                    return Cursor()
            yield Connection()
    monkeypatch.setattr(db,'connection',tracked_connection)
    with scope('alice','team'):
        for include_definition in [False,True]:
            result=repository.datasets(include_catalog_definition=include_definition)
            assert len(result)==1 and result[0]['id']=='visible'
            assert result[0]['rows']==100000000 and result[0]['column_count']==300
            assert ('_catalog_definition' in result[0])==include_definition
            assert 'profile' not in result[0]
    assert max(transferred)<1000, transferred


def test_recent_jobs_project_results_and_recheck_private_replies(database, monkeypatch):
    points = {'dataset_id': 'output', 'value': {'data': 'x' * 1_000_000}}
    rows = [
        ('chart', 'alice', 'chart', {}, points),
        ('hidden-input', 'alice', 'query', {'dataset_id': 'missing'}, points),
        ('private-peer', 'bob', 'agent_chat', {}, points),
        ('private-invalid', 'alice', 'agent_chat', {}, {'value': 'malformed reply'}),
        ('private-visible', 'alice', 'agent_chat', {}, {'value': {'text': 'authorized reply'}}),
    ]
    with db.connection() as conn:
        for identifier, actor, kind, payload, result in rows:
            conn.execute('''INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,result)
                VALUES (%s,'team',%s,%s,%s,'fixture','succeeded',%s)''',
                (identifier, actor, kind, Jsonb(payload), Jsonb(result)))

    original = db.connection
    transferred = []

    @contextmanager
    def tracked_connection():
        with original() as conn:
            class Connection:
                def execute(self, sql, *args):
                    cursor = conn.execute(sql, *args)
                    if 'ORDER BY created_at DESC LIMIT 20' not in sql:
                        return cursor

                    class Cursor:
                        def fetchall(self):
                            result = cursor.fetchall()
                            transferred.append(len(json.dumps(result, default=str)))
                            return result

                    return Cursor()

            yield Connection()

    monkeypatch.setattr(db, 'connection', tracked_connection)
    with scope('alice', 'team'):
        jobs = {row['id']: row for row in repository.list_jobs()}
        assert {identifier: row['result'] for identifier, row in jobs.items()} == {
            'chart': {'dataset_id': 'output'}, 'private-visible': None,
        }
        assert repository.get('chart')['result'] == points
    assert len(transferred) == 1 and transferred[0] < 2_000, transferred


def test_interactive_admission_checks_definitions_without_reading_profiles(database, monkeypatch):
    profile = {'rows': 1, 'columns': [{'name': f'column_{index}'} for index in range(300)]}
    datasets = [
        ('visible', {'kind': 'file'}, True),
        ('unpublished', {'kind': 'file'}, False),
        ('derived', {'kind': 'pivot', 'source_id': 'trashed'}, True),
        ('trashed', {'kind': 'file'}, True),
    ]
    with db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status) VALUES ('origin','team','alice','demo','{}','fixture','succeeded')")
        for identifier, definition, published in datasets:
            conn.execute('''INSERT INTO prism_datasets(workspace,id,name,definition,profile,published,actor,origin_job,fence)
                VALUES ('team',%s,%s,%s,%s,%s,'alice','origin',1)''',
                (identifier, identifier, Jsonb(definition), Jsonb(profile), published))
        conn.execute("INSERT INTO prism_asset_trash VALUES ('team','dataset','trashed','trashed',now(),'alice')")

    original = repository.dataset_row
    reads = []

    def read(identifier, **kwargs):
        row = original(identifier, **kwargs)
        reads.append((identifier, set(row)))
        return row

    monkeypatch.setattr(repository, 'dataset_row', read)
    with scope('alice', 'team'):
        datasets_service.check_read_access('visible')
        for identifier, status in [('unpublished', 404), ('trashed', 410), ('derived', 410)]:
            with pytest.raises(HTTPException) as error:
                datasets_service.check_read_access(identifier)
            assert error.value.status_code == status
    assert reads == [('visible', {'definition'}), ('derived', {'definition'})]
