"""PostgreSQL job transport must not bypass private agent run ownership."""
from uuid import uuid4
import pytest
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from app.cluster import db,repository
from app.cluster.context import scope
from app.features.agent_support.run_retention import redact_run


def test_pg_agent_jobs_are_private_and_retention_cleans_only_matching_phases(cluster,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    workspace='agent-private-'+uuid4().hex
    other='agent-other-'+uuid4().hex
    run_id=uuid4().hex
    ids={kind:uuid4().hex for kind in ('agent_chat','agent_prompts','analysis','other_workspace')}
    with db.connection() as conn:
        conn.execute("INSERT INTO prism_agent_runs VALUES (%s,%s,'owner','{}','{}','completed',1,NULL,1,0,0,NULL,'2026-01-01T00:00:00+00:00','2026-01-01T00:00:00+00:00')",(run_id,workspace))
        for kind,identifier in ids.items():
            payload={'_agent_run':run_id,'spec':{'message':'private-message','user_answers':['private-answer']}}
            result={'value':{'task_summary':'private-summary'}}
            conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,result,error) VALUES (%s,%s,%s,%s,%s,%s,'succeeded',%s,'private-error')",
                         (identifier,other if kind=='other_workspace' else workspace,'owner','agent_chat' if kind=='other_workspace' else kind,Jsonb(payload),'fixture',Jsonb(result)))
    try:
        with scope('reader',workspace):
            for kind in ('agent_chat','agent_prompts'):
                with pytest.raises(HTTPException) as error:repository.get(ids[kind])
                assert error.value.status_code==404
            assert not {ids['agent_chat'],ids['agent_prompts']} & {row['id'] for row in repository.list_jobs()}
        with scope('owner',workspace):
            assert repository.get(ids['agent_chat'])['result']['value']['task_summary']=='private-summary'
            with db.connection() as conn:assert redact_run(conn,run_id)==1
            row=repository.get(ids['agent_chat'],raw=True)
            assert row['payload']=={'_agent_run':run_id,'_history_redacted':True}
            assert row['result']=={'history_redacted':True} and row['error'] is None
            assert repository.get(ids['analysis'])['result']['value']['task_summary']=='private-summary'
        with db.connection() as conn:
            untouched=conn.execute('SELECT result FROM prism_jobs WHERE workspace=%s AND id=%s',(other,ids['other_workspace'])).fetchone()
            assert untouched['result']['value']['task_summary']=='private-summary'
    finally:
        with db.connection() as conn:
            conn.execute('DELETE FROM prism_jobs WHERE workspace IN (%s,%s)',(workspace,other))
            conn.execute('DELETE FROM prism_agent_runs WHERE workspace IN (%s,%s)',(workspace,other))


@pytest.mark.parametrize('location',['request','result'])
def test_pg_private_transport_rechecks_discovered_dataset_access(cluster,monkeypatch,location):
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    workspace='agent-memory-'+uuid4().hex
    job_id=uuid4().hex;source=uuid4().hex
    ledger={'schema_version':1,'references':[{'kind':'dataset','id':source}]}
    payload={'spec':{'context':{'page':'builder'}}}
    result={'value':{'task_summary':'private-source-summary'}}
    if location=='request':payload['spec']['task_references']=ledger
    else:result['value']['task_references']=ledger
    with db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status,result) VALUES (%s,%s,'owner','agent_chat',%s,'fixture','succeeded',%s)",(job_id,workspace,Jsonb(payload),Jsonb(result)))
        conn.execute('INSERT INTO prism_datasets(workspace,id,name,definition,published,actor,origin_job,fence) VALUES (%s,%s,%s,%s,TRUE,%s,%s,1)',(workspace,source,'Private source',Jsonb({'kind':'file'}),'owner',job_id))
    try:
        with scope('owner',workspace):
            assert repository.get(job_id)['result']['value']['task_summary']=='private-source-summary'
            with db.connection() as conn:conn.execute("INSERT INTO prism_asset_trash VALUES (%s,'dataset',%s,'Private source','2026-01-01T00:00:00+00:00','owner')",(workspace,source))
            with pytest.raises(HTTPException) as error:repository.get(job_id)
            assert error.value.status_code==410
            assert all(row['id']!=job_id for row in repository.list_jobs())
    finally:
        with db.connection() as conn:
            conn.execute('DELETE FROM prism_asset_trash WHERE workspace=%s',(workspace,))
            conn.execute('DELETE FROM prism_datasets WHERE workspace=%s',(workspace,))
            conn.execute('DELETE FROM prism_jobs WHERE workspace=%s',(workspace,))
