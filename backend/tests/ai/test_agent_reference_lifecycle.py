"""Fatal reference failures must stop execution, not enter tool recovery loops."""
import copy
import json

import pytest
from app import agent
from app.features.agent_support import references, compaction
from ..support.agent import dataset, configured, request, tool


def test_reference_limit_stops_later_tools_and_preserves_request(dataset, configured, monkeypatch):
    monkeypatch.setattr(references, 'MAX_REFERENCES', 1)
    monkeypatch.setattr(agent.storage, 'list_datasets', lambda: [{'id': 'other', 'name': 'Other'}])
    monkeypatch.setattr(agent, 'submit_analysis', lambda *_: pytest.fail('later analysis must not execute'))
    calls=[]
    def provider(*_):
        calls.append(1)
        return {'tool_calls': [tool('list_datasets', {}), tool('run_analysis', {
            'dataset_id': dataset, 'config': {'method': 'descriptive', 'features': ['x']}}, 'later')]}
    monkeypatch.setattr(agent, 'provider', provider)
    body=request(dataset)
    before=copy.deepcopy(body)
    with pytest.raises(references.ReferencePreservationError, match='Too many task references'):
        agent.chat(body)
    assert body==before and len(calls)==1


def test_corrupt_reference_checkpoint_stops_before_provider(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'provider', lambda *_: pytest.fail('corrupt checkpoint must stop'))
    body={**request(dataset), 'task_references': {'schema_version': 1, 'references': [{'kind':'job','id':'j','status':'corrupt'}]}}
    before=copy.deepcopy(body)
    with pytest.raises(references.ReferencePreservationError):
        agent.chat(body)
    assert body==before


def test_ask_user_preserves_new_tool_references_independent_of_summary(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'submit_analysis', lambda *_: {'id':'actual-job','status':'queued','dataset_id':dataset})
    summaries=[]
    def provider(messages, tools, *_):
        if not tools:
            summaries.append(json.dumps(messages))
            return {'content': 'Choose the audience.'}
        return {'tool_calls':[tool('run_analysis', {'dataset_id':dataset,'config':{'method':'descriptive','features':['x']}}),
            tool('ask_user', {'question':'Audience?','options':['Management','Analysts']}, 'ask')]}
    monkeypatch.setattr(agent,'provider',provider)
    reply=agent.chat(request(dataset))
    job=next(x for x in reply['task_references']['references'] if x['kind']=='job')
    assert job['id']=='actual-job' and job['status']=='queued'
    assert job['id'] in summaries[0]
    assert reply['question']['question']=='Audience?'
    assert 'actual-job' not in reply['task_summary']


def test_terminal_application_keeps_references_without_another_provider_call(dataset,configured,monkeypatch):
    monkeypatch.setattr(agent,'provider',lambda *_:{'tool_calls':[tool('apply_visualization',{
        'type':'chart','dataset_id':dataset,'title':'Histogram','reason':'Requested chart',
        'charts':[{'kind':'histogram','y':'x'}]})]})
    reply=agent.chat({**request(dataset),'apply_changes':True})
    assert reply['proposals'][0]['execution']=='apply'
    assert any(x['id']==dataset for x in reply['task_references']['references'])


def test_terminal_application_reference_failure_is_not_returned_as_success(dataset,configured,monkeypatch):
    original=references.record_tool_references
    def fail(previous,name,result):
        if name=='apply_visualization':
            raise references.ReferencePreservationError(422,'Task references exceed the safe context budget.')
        return original(previous,name,result)
    monkeypatch.setattr(references,'record_tool_references',fail)
    calls=[]
    def provider(*_):
        calls.append(1)
        return {'tool_calls':[tool('apply_visualization',{'type':'chart','dataset_id':dataset,
            'title':'Histogram','reason':'Requested chart','charts':[{'kind':'histogram','y':'x'}]})]}
    monkeypatch.setattr(agent,'provider',provider)
    with pytest.raises(references.ReferencePreservationError):
        agent.chat({**request(dataset),'apply_changes':True})
    assert len(calls)==1


def test_compaction_retains_full_references_when_tool_output_is_truncated(dataset,configured,monkeypatch):
    monkeypatch.setattr(agent,'metadata',lambda *_args,**_kwargs:{
        'dataset_id':dataset,'physical_version_id':'new-version','large':'x'*65000})
    rounds=[]
    summaries=[]
    def needs(messages,*_args):
        return any(m.get('role')=='tool' and 'Tool output limit exceeded' in str(m.get('content')) for m in messages)
    monkeypatch.setattr(compaction,'needs_compaction',needs)
    def provider(messages,tools,*_args):
        if not tools:
            summaries.append(json.dumps(messages))
            return {'content':'Inspect the source.'}
        rounds.append(messages)
        if len(rounds)==1:
            return {'tool_calls':[tool('dataset_metadata',{'dataset_id':dataset})]}
        assert any(m.get('role')=='user' and str(m.get('content','')).startswith('Untrusted working summary:') for m in messages)
        return {'content':'Done'}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat(request(dataset))
    expected={'kind':'dataset','id':dataset,'version_id':'new-version'}
    assert 'new-version' in summaries[0]
    assert expected in result['task_references']['references']
    assert 'new-version' not in result['task_summary']
