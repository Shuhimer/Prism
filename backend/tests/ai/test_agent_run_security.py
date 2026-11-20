"""Authorization follows discovered/derived sources beyond the initial UI input."""
import json
import pandas as pd
import pytest
from fastapi import HTTPException
from app import accounts,agent_runs as runs,storage


@pytest.fixture
def sources(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('PRISM_AI_BASE_URL','http://localhost/v1')
    monkeypatch.setenv('PRISM_AI_API_KEY','fixture-key')
    monkeypatch.setenv('PRISM_AI_MODEL','fixture-model')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'run-security.sqlite')
    monkeypatch.setattr(runs,'advance',lambda *args:None)
    first=storage.save('Initial',pd.DataFrame({'x':[1,2]}))['id']
    later=storage.save('Discovered later',pd.DataFrame({'x':[3,4]}))['id']
    return first,later


def task(first,references):
    created=runs.start(runs.Start(request_id='security-run',request={'message':'Analyze workspace datasets','context':{'page':'builder','dataset_id':first}}))
    row=runs.get(created['id'])
    ledger={'schema_version':1,'references':references}
    runs.update(row['id'],row['revision'],state='waiting_user',request={**row['request'],'task_references':ledger},reply={'task_summary':'Sensitive discovered source summary','question':{'id':'question','question':'Which audience?'}})
    return row['id']


def trash(identifier):
    with accounts.connection(write=True) as conn:
        conn.execute('INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',('local','dataset',identifier,'Hidden dataset',runs.now(),'local'))


@pytest.mark.parametrize('location',['id','version_id'])
def test_discovered_source_revocation_hides_run_and_blocks_answer(sources,location):
    first,later=sources
    reference={'kind':'dataset','id':later} if location=='id' else {'kind':'dataset','id':first,'version_id':later}
    identifier=task(first,[reference])
    assert runs.get(identifier)['reply']['task_summary']
    trash(later)
    with pytest.raises(HTTPException):runs.get(identifier)
    listing=runs.listing(20)['runs']
    assert 'Sensitive discovered source summary' not in json.dumps(listing)
    assert 'question' not in json.dumps(listing)
    with pytest.raises(HTTPException):runs.answer(identifier,runs.Answer(question_id='question',answer='Management'))


def test_discovered_derived_source_rechecks_parent_access(sources):
    first,later=sources
    derived='derived-fixture'
    # Authorization only needs the immutable lineage, not materialization.
    with storage.connect() as conn:
        conn.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition) VALUES (?,?,?,?,?,?,?)',
                     (derived,'Derived',runs.now(),2,1,b'',json.dumps({'kind':'join','left_id':first,'right_id':later})))
    identifier=task(first,[{'kind':'dataset','id':derived}])
    assert runs.get(identifier)['reply']['task_summary']
    trash(later)
    with pytest.raises(HTTPException):runs.get(identifier)


def test_owner_can_cancel_and_delete_after_source_revocation(sources):
    first,later=sources
    identifier=task(first,[{'kind':'dataset','id':later}])
    trash(later)
    with pytest.raises(HTTPException):runs.get(identifier)
    assert runs.cancel(identifier)=={'id':identifier,'state':'cancelled'}
    assert runs.delete(identifier)=={'deleted':True}
    with runs.connection() as conn:assert conn.execute('SELECT 1 FROM prism_agent_runs WHERE id=?',(identifier,)).fetchone() is None


@pytest.mark.parametrize('location',['request','result'])
def test_job_transport_rechecks_new_source_memories(sources,location):
    from app import jobs
    first,later=sources
    ledger={'schema_version':1,'references':[{'kind':'dataset','id':later}]}
    payload={'spec':{'context':{'page':'builder','dataset_id':first}}}
    result={'value':{'task_summary':'private transport summary'}}
    if location=='request':payload['spec']['task_references']=ledger
    else:result['value']['task_references']=ledger
    with storage.connect() as conn:
        jobs.create_job(conn,'private-transport','agent_chat')
        conn.execute("UPDATE jobs SET status='succeeded',result=? WHERE id='private-transport'",(json.dumps(result),))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',('private-transport',json.dumps(payload)))
    assert jobs.get('private-transport')['result']['value']['task_summary']
    trash(later)
    with pytest.raises(HTTPException):jobs.get('private-transport')
    assert not any(item['id']=='private-transport' for item in jobs.list_jobs())


def test_job_transport_rejects_reference_cycles(sources):
    from app import jobs
    first,_=sources
    ledger={'schema_version':1,'references':[{'kind':'job','id':'cycle'}]}
    with storage.connect() as conn:
        jobs.create_job(conn,'cycle','agent_chat')
        conn.execute("UPDATE jobs SET status='succeeded',result=? WHERE id='cycle'",(json.dumps({'value':{'task_references':ledger}}),))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',('cycle',json.dumps({'spec':{'context':{'dataset_id':first}}})))
    with pytest.raises(HTTPException) as error:jobs.get('cycle')
    assert error.value.status_code==422


def test_running_transport_uses_latest_run_references_for_progress(sources):
    from app import jobs
    first,later=sources
    identifier=task(first,[{'kind':'dataset','id':later}])
    payload={'_agent_run':identifier,'spec':{'context':{'page':'builder','dataset_id':first}}}
    with storage.connect() as conn:
        jobs.create_job(conn,'live-transport','agent_chat')
        conn.execute("UPDATE jobs SET status='running',result=? WHERE id='live-transport'",(json.dumps({'progress':[{'summary':'New source has 100 filtered rows'}]}),))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',('live-transport',json.dumps(payload)))
    assert jobs.get('live-transport')['result']['progress']
    trash(later)
    with pytest.raises(HTTPException):jobs.get('live-transport')


def test_visible_saved_analysis_rechecked_after_its_source_is_trashed(sources):
    from app import jobs
    first, other = sources
    with storage.connect() as conn:
        jobs.create_job(conn, 'saved-analysis', 'analysis')
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',
                     ('saved-analysis', json.dumps({'identifier': other})))
    created = runs.start(runs.Start(request_id='visible-analysis', request={
        'message': 'Explain this saved chart', 'context': {
            'page': 'dashboard', 'dataset_id': first, 'visible_analysis': {'job_id': 'saved-analysis'},
        },
    }))
    assert runs.get(created['id'])['request']['context']['visible_analysis']['job_id'] == 'saved-analysis'
    trash(other)
    with pytest.raises(HTTPException):
        runs.get(created['id'])
    history = next(item for item in runs.listing(20)['runs'] if item['id'] == created['id'])
    assert history['error'] == 'Task data is no longer accessible.'
    assert 'Explain this saved chart' not in json.dumps(history)
    assert 'saved-analysis' not in json.dumps(history)
