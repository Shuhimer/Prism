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


@pytest.mark.parametrize('answer',[' ', '\t\n'])
def test_chat_user_answers_reject_whitespace_only(answer):
    with pytest.raises(ValidationError):
        agent.ChatRequest.model_validate({
            'message':'Continue the report',
            'context':{'page':'builder'},
            'user_answers':[{'question_id':'q1','question':'Audience?','answer':answer}],
        })


def test_question_prompt_and_options_are_normalized_without_losing_free_text():
    question=agent.UserQuestion.model_validate({
        'question':'  Which audience?  ',
        'options':[' Management ', ' ', 'Analysts', 'Management'],
    })
    assert question.question=='Which audience?'
    assert question.options==['Management','Analysts']
    assert agent.UserQuestion.model_validate({'question':'Audience?'}).options==[]
    with pytest.raises(ValidationError):agent.UserQuestion.model_validate({'question':'   ','options':['Management']})
    request=agent.ChatRequest.model_validate({
        'message':'Continue the report',
        'context':{'page':'builder'},
        'user_answers':[{'question_id':'q1','question':'Audience?','answer':' Management '}],
    })
    assert request.user_answers[0].answer==' Management '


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


def test_small_context_loads_permitted_tools_and_keeps_full_service_validation(dataset, configured, monkeypatch):
    from app.features.agent_support.tool_window import SELECT
    original=agent.require_enabled
    monkeypatch.setattr(agent,'require_enabled',lambda **kwargs:{**original(**kwargs),'context_window':32768})
    rounds=[]
    def provider(messages,tools,*_):
        names={tool_schema['function']['name'] for tool_schema in tools}
        assert estimate(messages,tools)<32768*.8
        rounds.append(names)
        if len(rounds)==1:
            assert names=={SELECT}
            choices=tools[0]['function']['parameters']['properties']['names']['items']['enum']
            assert 'dataset_metadata' in choices and 'apply_visualization' not in choices
            return {'tool_calls':[tool(SELECT,{'names':['dataset_metadata']})]}
        if len(rounds)==2:
            assert names=={SELECT,'dataset_metadata'}
            return {'tool_calls':[tool('dataset_metadata',{'dataset_id':dataset,'columns':['x']})]}
        assert any(m['role']=='tool' and dataset in m['content'] for m in messages)
        return {'content':'I inspected the selected source.'}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat(request(dataset))
    assert len(rounds)==3
    assert any(ref['id']==dataset for ref in result['task_references']['references'])


def test_fixed_contract_never_pays_for_a_summary_that_cannot_fit():
    messages=[{'role':'system','content':'A'*10000},{'role':'user','content':'Goal'}]
    with pytest.raises(HTTPException,match='exceed this model context'):
        compact_messages(messages,[],{'context_window':8192},lambda *_:pytest.fail('static overhead cannot be summarized'))


def test_image_calibration_does_not_count_the_same_attachment_twice():
    from app.features.agent_support.compaction import image_tokens
    messages=[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/png;base64,AAAA'}}]}]
    usage={'bytes':wire_size(messages,[]),'tokens':4200,'image_tokens':image_tokens(messages)}
    assert estimate(messages,[],usage)==4200
    assert estimate(messages*2,[],usage)>8200


def test_short_turns_are_compacted_before_reaching_transport_history_limit(dataset, configured, monkeypatch):
    seen=[]
    def provider(messages,tools,*_):
        if not tools:
            seen.append(messages)
            return {'content':'Remember the selected audience and region.'}
        assert any(m.get('content')=='Untrusted working summary:\nRemember the selected audience and region.' for m in messages)
        return {'content':'Ready.'}
    monkeypatch.setattr(agent,'provider',provider)
    value=agent.chat({**request(dataset),'history':[{'role':'user','content':'short'} for _ in range(510)]})
    assert seen and value['task_summary']


def test_small_window_followup_compacts_prior_goal_then_uses_evidence_and_prepares_dashboard(dataset,configured,monkeypatch):
    """Exercise the selected model, prompt compaction, read tools and a permitted UI action together."""
    from app.features.agent_support.tool_window import SELECT
    original=agent.require_enabled
    monkeypatch.setattr(agent,'require_enabled',lambda **kwargs:{**original(**kwargs),'context_window':32768})
    seen_goal = False
    step = 0
    def provider(messages,tools,*_):
        nonlocal seen_goal,step
        if not tools:
            if 'regional managers' in str(messages):
                seen_goal=True
            return {'content':'Audience: regional managers. Use the approved dataset and explain the distribution.'}
        step+=1
        assert estimate(messages,tools)<32768*.8
        assert 'regional managers' in str(messages) and 'Now build the dashboard' in str(messages)
        if step==1:return {'tool_calls':[tool(SELECT,{'names':['dataset_metadata']})]}
        if step==2:return {'tool_calls':[tool('dataset_metadata',{'dataset_id':dataset,'columns':['x']})]}
        if step==3:return {'tool_calls':[tool(SELECT,{'names':['apply_visualization']})]}
        if step==4:
            assert any(s['function']['name']=='apply_visualization' for s in tools)
            assert any('dataset_metadata' in str(m) or dataset in str(m) for m in messages)
            return {'tool_calls':[tool('apply_visualization',{'type':'dashboard','dataset_id':dataset,
                'title':'Regional report','reason':'Requested report','charts':[{'kind':'histogram','y':'x'}]})]}
        pytest.fail('unexpected provider call')
    monkeypatch.setattr(agent,'provider',provider)
    reply=agent.chat({**request(dataset),'message':'Now build the dashboard','apply_changes':True,
        'history':[{'role':'user','content':'regional managers'},*[{'role':'assistant','content':'x'*1000} for _ in range(38)]]})
    assert seen_goal and reply['task_summary']
    assert reply['proposals'][0]['execution']=='apply' and reply['proposals'][0]['type']=='dashboard'
    assert any(ref['id']==dataset for ref in reply['task_references']['references'])
