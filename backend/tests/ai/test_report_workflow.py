import json
import time
import pandas as pd
import pytest
from app import agent,storage
from app.features.agent_support.preparation import PreparationTool,submit,result
from ..support.agent import dataset,configured,request,tool


def test_multiple_dataset_report_authorizes_each_chart(dataset):
    other=storage.save('second',pd.DataFrame({'cost':[4.,5.]}))['id']
    body={'type':'dashboard','dataset_id':dataset,'title':'Report','reason':'Two independent sources','charts':[{'kind':'histogram','y':'x'},{'kind':'histogram','y':'cost'}],'chart_dataset_ids':[dataset,other],'report_notes':['Sources reviewed; no join inferred.']}
    proposal=agent.validate_proposal(body)
    assert proposal['chart_dataset_ids']==[dataset,other]
    with pytest.raises(Exception):agent.validate_proposal({**body,'chart_dataset_ids':[dataset,'missing-source']})
    with pytest.raises(ValueError):agent.validate_proposal({**body,'chart_dataset_ids':[dataset]})


def test_preparation_creates_real_derived_output_without_mutating_source(dataset):
    args=PreparationTool(dataset_id=dataset,recipe={'name':'Cleaned report input','expected_version':storage.resolve_identifier(dataset),'steps':[{'kind':'fill_null','column':'x','value':0}]})
    job=submit(args)
    for _ in range(300):
        value=result(job['id'])
        if value['status'] in {'succeeded','failed'}:break
        time.sleep(.02)
    assert value['status']=='succeeded',value
    assert value['dataset_id']!=dataset
    assert storage.get(dataset)['rows']==4
    assert storage.get(value['dataset_id'])['rows']==4
    with pytest.raises(ValueError):submit(PreparationTool(dataset_id=dataset,recipe={'name':'code','expected_version':storage.resolve_identifier(dataset),'mode':'python','code':'result=df'}))


def test_prepare_yields_and_continues_to_dashboard(dataset,configured,monkeypatch):
    count=0
    def provider(messages,*unused):
        nonlocal count
        count+=1
        if count==1:return {'tool_calls':[tool('run_preparation',{'dataset_id':dataset,'recipe':{'name':'Prepared','expected_version':storage.resolve_identifier(dataset),'steps':[{'kind':'fill_null','column':'x','value':0}]}})]}
        if count==2:return {'tool_calls':[tool('get_task_result',{'job_id':job_id})]}
        value=json.loads(messages[-1]['content'])
        assert value['status']=='succeeded'
        return {'tool_calls':[tool('apply_visualization',{'type':'dashboard','dataset_id':dataset,'title':'Prepared report','reason':'Actual preparation completed','charts':[{'kind':'histogram','y':'x'}],'chart_dataset_ids':[value['dataset_id']],'report_notes':['Prepared output; source preserved.']})]}
    monkeypatch.setattr(agent,'provider',provider)
    body={**request(dataset),'apply_changes':True,'continue_analysis':True}
    first=agent.chat(body);job_id=first['continuation']['job_ids'][0]
    for _ in range(300):
        if result(job_id)['status']=='succeeded':break
        time.sleep(.02)
    final=agent.chat({**body,'context':{**body['context'],'analysis_job_ids':[job_id]},'continuation_round':1})
    assert final['proposals'][0]['execution']=='apply'
    assert final['proposals'][0]['chart_dataset_ids'][0]!=dataset
