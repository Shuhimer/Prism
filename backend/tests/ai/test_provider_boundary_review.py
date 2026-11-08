"""Provider boundary regressions: no blank success or ambiguous tool execution."""
import json,time
import pytest
from fastapi import HTTPException
from app import agent,ai_models
from app.features.ai_stream import read_completion
from ..support.agent import dataset,configured,request,tool

class Response:
    def __init__(self,body):self.body=body
    def iter_content(self,size):
        for offset in range(0,len(self.body),7):yield self.body[offset:offset+7]

def test_stream_preserves_refusal():
    events=[{'choices':[{'delta':{'refusal':'Unable to '}}]}, {'choices':[{'delta':{'refusal':'complete this request.'},'finish_reason':'stop'}]}]
    body=''.join('data: '+json.dumps(event)+'\n\n' for event in events)+'data: [DONE]\n\n'
    assert read_completion(Response(body.encode()),5)['choices'][0]['message']['refusal']=='Unable to complete this request.'

@pytest.mark.parametrize('finish',['stop','content_filter'])
def test_refusal_or_content_filter_never_forces_an_action(dataset,configured,monkeypatch,finish):
    calls=[]
    def provider(*args):
        calls.append(1)
        return {'content':None,'refusal':'Unable to complete this request.' if finish=='stop' else None,'_finish_reason':finish}
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat({**request(dataset),'apply_changes':True})
    assert result['message'].strip() and not result['proposals']
    assert len(calls)==1

@pytest.mark.parametrize('calls',[
    [tool('dataset_metadata',{'dataset_id':'fixture'},'duplicate'),tool('dataset_metadata',{'dataset_id':'fixture'},'duplicate')],
    [tool('describe_screen',{},'')],
    [tool('',{},'valid-id')],
])
def test_ambiguous_envelope_rejected_before_executing_tools(dataset,configured,monkeypatch,calls):
    executed=[]
    monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':calls})
    monkeypatch.setattr(agent,'metadata',lambda *args,**kwargs:executed.append(1))
    with pytest.raises(HTTPException) as error:agent.chat(request(dataset))
    assert error.value.status_code==502
    assert not executed

@pytest.mark.parametrize('content',[None,'','   '])
def test_empty_non_truncated_completion_is_not_success(monkeypatch,content):
    monkeypatch.setattr('app.ai_usage.reserve',lambda:None)
    monkeypatch.setattr(ai_models,'provider_post',lambda *args,**kwargs:{'choices':[{'message':{'content':content},'finish_reason':'stop'}]})
    token=agent._ACTIVE_MODEL.set({'id':'test','model':'test','timeout_seconds':5})
    try:
        with pytest.raises(HTTPException) as error:agent.provider([],[],time.monotonic()+5)
        assert error.value.status_code==502
    finally:agent._ACTIVE_MODEL.reset(token)


def test_long_unicode_completion_fits_transport_not_model_token_limits():
    content='긴 응답 '*60000  # UTF-8 transport exceeds the old 512 KB cap.
    body=('data: '+json.dumps({'choices':[{'delta':{'content':content},'finish_reason':'stop'}]},ensure_ascii=False)+'\n\ndata: [DONE]\n\n').encode()
    class LargeResponse:
        def iter_content(self,size):
            for offset in range(0,len(body),4096):yield body[offset:offset+4096]
    with pytest.raises(ValueError,match='exceeds limit'):
        read_completion(LargeResponse(),5,limit=512000)
    assert read_completion(LargeResponse(),5)['choices'][0]['message']['content']==content
