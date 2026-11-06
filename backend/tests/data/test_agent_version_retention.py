"""Automatic SQL-version GC must honor discovery-time durable task pins."""
import json
from datetime import timedelta
import pandas as pd
import pytest
from fastapi import HTTPException
from app import accounts, activity, assets, agent_runs as runs, managed_sources as managed, storage
from ..support.managed_sources import source, create


@pytest.fixture
def versions(source):
    state=create()
    old=storage.save('old',pd.DataFrame({'x':[1,2]}))['id']
    new=storage.save('new',pd.DataFrame({'x':[3,4]}))['id']
    with managed.connection() as conn:
        state['current_version_id']=new
        state['versions']=[{'version_id':new}]
        managed.write(conn,state)
        for identifier in (old,new):
            conn.execute('INSERT INTO prism_managed_versions VALUES (?,?,?)',('local',identifier,state['id']))
        conn.execute('UPDATE datasets SET created_at=? WHERE id=?',((activity.now()-timedelta(days=40)).isoformat(),old))
    with accounts.connection(write=True) as conn:
        assets.policy(conn)
        conn.execute('UPDATE prism_asset_policy SET history_count=1,trash_days=1')
    return state['id'],old,new


def save_run(source_id,version,*,state='waiting_user',days=0,workspace='local',where='pins'):
    stamp=(activity.now()-timedelta(days=days)).isoformat()
    request={'message':'Analyze workspace','context':{'page':'builder'}};reply={}
    ledger={'schema_version':1,'references':[{'kind':'dataset','id':source_id,'version_id':version}]}
    if where=='pins':request['_dataset_pins']={source_id:version}
    else:(request if where=='request' else reply)['task_references']=ledger
    with runs.connection(write=True) as conn:
        conn.execute('INSERT INTO prism_agent_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                     ('task',workspace,'local',json.dumps(request),json.dumps(reply),state,1,None,1,2,100,None,stamp,stamp))


def collect():
    with accounts.connection(write=True) as conn:assets.prune_source_versions(conn)


def exists(identifier):
    with storage.connect() as conn:return conn.execute('SELECT 1 FROM datasets WHERE id=?',(identifier,)).fetchone() is not None


@pytest.mark.parametrize('state',['waiting_user','ready','paused','running','waiting_jobs','completed'])
def test_dynamically_discovered_pin_survives_automatic_gc(versions,state):
    source_id,old,new=versions
    save_run(source_id,old,state=state)
    collect()
    assert exists(old) and exists(new)
    with runs.connection(write=True) as conn:conn.execute('DELETE FROM prism_agent_runs WHERE id=?',('task',))
    collect()
    assert not exists(old) and exists(new)


@pytest.mark.parametrize('where',['request','reply'])
def test_structured_dataset_reference_protects_version_without_initial_job_pins(versions,where):
    source_id,old,_=versions
    save_run(source_id,old,where=where)
    collect()
    assert exists(old)


@pytest.mark.parametrize('state,days,workspace,retained',[
    ('paused',40,'local',False),('running',40,'local',True),('waiting_user',0,'other',False)])
def test_retention_expiry_and_workspace_scope(versions,state,days,workspace,retained):
    source_id,old,_=versions
    save_run(source_id,old,state=state,days=days,workspace=workspace)
    collect()
    assert exists(old)==retained


def test_explicit_source_deletion_still_allowed_and_blocks_run_access(versions):
    source_id,old,_=versions
    save_run(source_id,old)
    assert runs.get('task')['state']=='waiting_user'
    assert assets.delete('managed_source',source_id,assets.DeleteSpec())['deleted']
    with pytest.raises(HTTPException) as error:runs.get('task')
    assert error.value.status_code==410


def test_workspace_ai_history_policy_controls_waiting_run_protection(versions):
    from app import ai_policy
    source_id,old,new=versions
    save_run(source_id,old,state='waiting_user',days=2)
    ai_policy.put_policy(ai_policy.Policy(run_retention_days=1))
    collect()
    assert not exists(old) and exists(new)
