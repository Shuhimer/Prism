"""Discovery-time version pinning and durable application receipts."""
import pandas as pd
import pytest
from fastapi import HTTPException
from app import agent_runs as runs,storage,managed_sources as managed
from app.features.dashboards import service
from app.features.dashboards.schemas import BoardBody
from ..support.managed_sources import source,create
from ..support.agent import configured


def seed(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(runs,'advance',lambda *_:None)
        row=runs.start(runs.Start(request_id='checkpoint',request={'message':'Analyze all sources','context':{'page':'builder'}}))
    runs.update(row['id'],row['revision'],state='running')
    return runs.get(row['id'])


def test_discovered_source_stays_on_original_version_after_phase_restart(source,configured,monkeypatch):
    state=create()
    old=storage.save('old',pd.DataFrame({'x':[1,2]}))['id']
    new=storage.save('new',pd.DataFrame({'x':[10,20,30]}))['id']
    with managed.connection() as conn:
        state['current_version_id']=old
        state['versions']=[{'version_id':old},{'version_id':new}]
        managed.write(conn,state)
        for identifier in (old,new):conn.execute('INSERT INTO prism_managed_versions VALUES (?,?,?)',('local',identifier,state['id']))
    row=seed(monkeypatch)
    assert row['request']['_dataset_pins']=={}
    with runs.execution(row['id'],0):
        assert storage.get(state['id'])['rows']==2
        runs.checkpoint_pins()
        key=runs.tool_key('analysis',{'identifier':state['id'],'spec':{}})
    with managed.connection() as conn:
        state['current_version_id']=new
        managed.write(conn,state)
    with runs.execution(row['id'],0):
        assert storage.get(state['id'])['rows']==2
        assert runs.tool_key('analysis',{'identifier':state['id'],'spec':{}})==key
    assert runs.get(row['id'])['request']['_dataset_pins']=={state['id']:old}


def test_dashboard_completion_requires_saved_stable_application_id(source,configured,monkeypatch):
    row=seed(monkeypatch)
    proposal={'type':'dashboard','application_id':'task-0-0'}
    runs.update(row['id'],row['revision'],state='ready',reply={'proposals':[proposal]})
    with pytest.raises(HTTPException) as error:runs.complete(row['id'])
    assert error.value.status_code==409
    assert runs.get(row['id'])['state']=='ready'
    board=service.put_dashboard('agent-task-0-0',BoardBody(name='Verified report',widgets=[]))
    result=runs.complete(row['id'])
    assert result['state']=='completed'
    assert result['reply']['applied_assets']==[{'kind':'dashboard','id':board['id'],'revision':board['revision']}]
    assert {'kind':'board','id':board['id'],'revision':board['revision'],'status':'succeeded'} in result['reply']['task_references']['references']
    assert runs.complete(row['id'])['state']=='completed'


def test_partial_proposal_ack_does_not_complete_unapplied_sibling(source,configured,monkeypatch):
    row=seed(monkeypatch)
    proposals=[{'type':'chart','application_id':f'{row["id"]}-{i}'} for i in range(2)]
    runs.update(row['id'],row['revision'],state='ready',reply={'proposals':proposals})
    with pytest.raises(HTTPException):runs.complete(row['id'])
    first=runs.complete(row['id'],runs.ApplicationAck(application_ids=[proposals[0]['application_id']]))
    assert first['state']=='ready'
    assert first['reply']['proposals'][0]['applied']
    assert not first['reply']['proposals'][1].get('applied')
    assert runs.complete(row['id'],runs.ApplicationAck(application_ids=[proposals[0]['application_id']]))['state']=='ready'
    with pytest.raises(HTTPException):runs.complete(row['id'],runs.ApplicationAck(application_ids=['other-run']))
    assert runs.complete(row['id'],runs.ApplicationAck(application_ids=[proposals[1]['application_id']]))['state']=='completed'


def test_successful_summary_checkpoint_replaces_history_once_across_worker_restarts(source,configured,monkeypatch):
    row=seed(monkeypatch)
    turn={'role':'user','content':'Write for regional managers.'}
    answer={'question_id':'audience','question':'Which region?','answer':'West'}
    request={**row['request'],'history':[turn],'user_answers':[answer]}
    runs.update(row['id'],row['revision'],request=request)
    with runs.execution(row['id'],0):
        runs.checkpoint_references({'schema_version':1,'references':[]})
    assert runs.get(row['id'])['request']['history']==[turn]
    with runs.execution(row['id'],0):
        runs.checkpoint_references({'schema_version':1,'references':[]},summary='Audience: regional managers. West.')
    with runs.execution(row['id'],0) as restarted:
        saved=restarted['request']
        assert saved['history']==[] and saved['task_summary']=='Audience: regional managers. West.'
        assert saved['message']==request['message'] and saved['user_answers']==[answer]
