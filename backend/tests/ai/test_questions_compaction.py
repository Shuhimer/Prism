import json
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import agent,ai_models
from app.features.agent_support.compaction import needs_compaction,compact_messages,summarize,estimate,wire_size
from ..support.agent import dataset,configured,request,tool


def test_question_pauses_tools_and_answers_resume_goal(dataset,configured,monkeypatch):
    calls=[]
    def provider(messages,tools,*args):
        calls.append(messages)
        if not tools:return {'content':'Goal: create report. Dataset inspected. Pending: choose audience. No dashboard saved.'}
        if len(calls)==1:return {'tool_calls':[tool('ask_user',{'question':'Who will read this report?','options':['Management','Analysts'],'reason':'Changes report detail.'}),tool('run_analysis',{'dataset_id':dataset,'config':{'method':'descriptive','features':['x']}},'later')]}
        assert any('Management' in str(m['content']) for m in messages if m.get('role')=='user')
        return {'tool_calls':[tool('apply_visualization',{'type':'dashboard','dataset_id':dataset,'title':'Management report','reason':'Answered audience','charts':[{'kind':'histogram','y':'x'}]})]}
    monkeypatch.setattr(agent,'provider',provider)
    body={**request(dataset),'message':'Create a report','apply_changes':True}
    first=agent.chat(body)
    assert first['question']['options']==['Management','Analysts']
    assert first['analysis_jobs']==[] and first['proposals']==[]
    final=agent.chat({**body,'task_summary':first['task_summary'],'user_answers':[{'question_id':first['question']['id'],'question':first['question']['question'],'answer':'Management'}]})
    assert final['proposals'][0]['execution']=='apply'


def test_80_percent_budget_includes_tools_without_output_limit():
    messages=[{'role':'user','content':'a'}];tools=[]
    config={'context_window':10000,'max_output_tokens':1000}
    usage={'tokens':7999,'bytes':wire_size(messages,tools)}
    assert not needs_compaction(messages,tools,config,usage)
    usage['tokens']=8000
    assert needs_compaction(messages,tools,config,usage)
    assert estimate(messages,[{'large':'x'*5000}])>estimate(messages,[])


def test_summary_keeps_goal_screen_and_facts_not_private_reasoning():
    messages=[{'role':'system','content':'Trusted'}, {'role':'user','content':'Untrusted screen context: revision=7'}, {'role':'user','content':'Make a report'}, {'role':'assistant','content':None,'reasoning_content':'PRIVATE deliberation','tool_calls':[tool('dataset_metadata',{'dataset_id':'d'},identifier='call1')]}, {'role':'tool','tool_call_id':'call1','content':json.dumps({'dataset_id':'d','mean':3,'junk':'x'*10000})}]
    seen=[]
    def invoke(transcript,limit):
        seen.append(transcript)
        return {'content':'Goal: report. Verified d mean=3 from metadata. Next: create chart; not yet saved.'}
    replacement,summary=compact_messages(messages,[],{'context_window':64000,'max_output_tokens':1000},invoke)
    assert 'PRIVATE' not in json.dumps(seen)
    assert 'mean=3' in summary and replacement[0]==messages[0]
    assert messages[1] in replacement and messages[2] in replacement
    assert not any(m.get('role')=='tool' or m.get('tool_calls') for m in replacement)


def test_failed_summary_leaves_input_unchanged():
    messages=[{'role':'system','content':'Policy'},{'role':'user','content':'Goal'}]
    original=json.dumps(messages)
    with pytest.raises(HTTPException):compact_messages(messages,[],{'context_window':64000},lambda *args:{'content':'','_finish_reason':'length'})
    assert json.dumps(messages)==original


def test_model_window_default_and_validation():
    settings=ai_models.ModelSettings(name='test',base_url='http://localhost/v1',model='test')
    assert settings.context_window==1048576
    with pytest.raises(ValidationError):ai_models.ModelSettings(name='test',base_url='http://localhost/v1',model='test',context_window=8191)


def test_question_summary_failure_never_executes_later_tools(dataset,configured,monkeypatch):
    def provider(messages,tools,*args):
        if not tools:return {'content':'','_finish_reason':'length'}
        return {'tool_calls':[tool('ask_user',{'question':'Audience?'}),tool('run_analysis',{'dataset_id':dataset,'config':{'method':'descriptive','features':['x']}},'later')]}
    monkeypatch.setattr(agent,'provider',provider)
    monkeypatch.setattr(agent,'submit_analysis',lambda *args:pytest.fail('must remain paused'))
    with pytest.raises(HTTPException,match='Unable to preserve'):
        agent.chat({**request(dataset),'apply_changes':True})


def test_private_reasoning_counts_toward_context_but_is_not_summarized():
    short=[{'role':'assistant','content':'result'}]
    long=[{**short[0],'reasoning_content':'x'*12000}]
    assert estimate(long,[])>estimate(short,[])+10000


def test_chat_automatically_summarizes_long_history_before_next_tool_call(dataset,configured,monkeypatch):
    summaries=[]
    def provider(messages,tools,*args):
        if not tools:
            summaries.append(messages)
            return {'content':'Goal: report. User chose management audience. Dataset known; no final assets yet.'}
        assert any(str(m.get('content','')).startswith('Untrusted working summary:') for m in messages)
        return {'content':'Ready to continue.'}
    monkeypatch.setattr(agent,'provider',provider)
    body={**request(dataset),'history':[{'role':'user','content':'Evidence '+'x'*7900} for _ in range(110)]}
    answer=agent.chat(body)
    assert summaries and answer['task_summary'].startswith('Goal: report')
    assert any(e['phase']=='compacting' for e in answer['progress'])


def test_provider_input_and_output_anchor_avoid_double_counting():
    messages=[{'role':'user','content':'question'},{'role':'assistant','content':'answer'}]
    usage={'tokens':8000,'bytes':wire_size(messages,[])}
    assert estimate(messages,[],usage)==8000
    assert needs_compaction(messages,[],{'context_window':10000},usage)
    messages.append({'role':'tool','content':'new verified evidence'})
    assert estimate(messages,[],usage)>8000
