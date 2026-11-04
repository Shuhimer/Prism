"""End-to-end agent contracts; model decisions are scripted, service tools are real."""
import json
import pytest
from fastapi import HTTPException
from ..support.agent import request,tool
from ..support.agent import dataset,configured
from app import agent


def test_analysis_handoff_releases_parent_before_model_wait(dataset,configured,monkeypatch):
    calls=[]
    monkeypatch.setattr(agent,'submit_analysis',lambda args:{'id':'child','kind':'analysis','status':'queued','dataset_id':dataset,'method':'descriptive'})
    def provider(*args):
        calls.append(1)
        if len(calls)>1:pytest.fail('Parent must yield rather than wait/poll its child')
        return {'tool_calls':[tool('run_analysis',{'dataset_id':dataset,'config':{'method':'descriptive','features':['x']}})]}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat({**request(dataset),'apply_changes':True,'continue_analysis':True})
    assert result['continuation']['job_ids']==['child']


def test_dashboard_can_include_validated_completed_analysis(dataset,monkeypatch):
    job={'id':'run','kind':'analysis','status':'succeeded','result':{'analysis':{'dataset_id':dataset,'method':'descriptive','metrics':[],'tables':[]}}}
    monkeypatch.setattr(agent.jobs,'get',lambda identifier:job)
    proposal={'type':'dashboard','title':'Automatic report','reason':'Based on actual results','dataset_id':dataset,'charts':[{'kind':'bar','x':'group','y':'x'}],'analysis_widgets':[{'job_id':'run','title':'Descriptive results'}]}
    result=agent.validate_proposal(proposal)
    assert result['analysis_widgets'][0]['job_id']=='run'
    job['status']='running'
    with pytest.raises(ValueError):agent.validate_proposal(proposal)


def test_real_analysis_is_read_before_dashboard_creation(dataset,configured,monkeypatch):
    import time
    responses=iter([
        {'tool_calls':[tool('dataset_metadata',{'dataset_id':dataset,'columns':['x']}),tool('analysis_catalog',{})]},
        {'tool_calls':[tool('run_analysis',{'dataset_id':dataset,'config':{'method':'descriptive','features':['x']}})]},
    ])
    monkeypatch.setattr(agent,'provider',lambda *args:next(responses))
    body={**request(dataset),'message':'Analyze data and create a dashboard','apply_changes':True,'continue_analysis':True}
    first=agent.chat(body)
    identifier=first['continuation']['job_ids'][0]
    for _ in range(200):
        job=agent.jobs.get(identifier)
        if job['status'] in {'succeeded','failed'}:break
        time.sleep(.02)
    assert job['status']=='succeeded',job
    seen=[]
    def resume(messages,*args):
        seen.append(messages)
        if len(seen)==1:return {'tool_calls':[tool('get_analysis_result',{'job_id':identifier})]}
        result=json.loads(messages[-1]['content'])
        assert result['status']=='succeeded' and result['dataset_id']==dataset
        assert result['tables']
        return {'tool_calls':[tool('apply_visualization',{'type':'dashboard','dataset_id':dataset,'title':'Computed report','reason':'Actual descriptive result','charts':[{'kind':'bar','x':'group','y':'x'}],'analysis_widgets':[{'job_id':identifier,'title':'Statistics'}]})]}
    monkeypatch.setattr(agent,'provider',resume)
    final=agent.chat({**body,'context':{**body['context'],'analysis_job_ids':[identifier]},'continuation_round':1})
    assert final['proposals'][0]['execution']=='apply'
    assert final['proposals'][0]['analysis_widgets'][0]['job_id']==identifier


@pytest.mark.parametrize('change',[{'kind':'agent_chat'},{'status':'failed'},{'result':{'analysis':{'dataset_id':'other'}}}])
def test_invalid_analysis_cannot_be_attached(dataset,monkeypatch,change):
    job={'kind':'analysis','status':'succeeded','result':{'analysis':{'dataset_id':dataset}}}|change
    monkeypatch.setattr(agent.jobs,'get',lambda identifier:job)
    with pytest.raises(ValueError):agent.validate_proposal({'type':'dashboard','dataset_id':dataset,'title':'Report','reason':'','analysis_widgets':[{'job_id':'bad','title':'Bad'}]})


@pytest.mark.parametrize('view',['plot','table'])
def test_missing_analysis_view_rejected(dataset,monkeypatch,view):
    monkeypatch.setattr(agent.jobs,'get',lambda identifier:{'kind':'analysis','status':'succeeded','result':{'analysis':{'dataset_id':dataset,'tables':[]}}})
    with pytest.raises(ValueError):agent.validate_proposal({'type':'dashboard','dataset_id':dataset,'title':'Report','reason':'','analysis_widgets':[{'job_id':'run','title':'Missing view','view':view}]})


def test_analysis_round_limit_removes_submission_tool(dataset,configured,monkeypatch):
    def provider(messages,tools,deadline):
        assert 'run_analysis' not in {tool['function']['name'] for tool in tools}
        return {'content':'No further analysis required.'}
    monkeypatch.setattr(agent,'provider',provider)
    agent.chat({**request(dataset),'continue_analysis':True,'continuation_round':3})


def test_analysis_widget_preserves_job_authorization(dataset,monkeypatch):
    def denied(identifier):raise HTTPException(404,'Not found')
    monkeypatch.setattr(agent.jobs,'get',denied)
    with pytest.raises(HTTPException) as error:agent.validate_proposal({'type':'dashboard','dataset_id':dataset,'title':'Report','reason':'','analysis_widgets':[{'job_id':'foreign','title':'Hidden'}]})
    assert error.value.status_code==404
