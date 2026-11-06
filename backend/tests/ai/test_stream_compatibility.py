import json
import time
import pytest
from app.features.ai_stream import read_completion,normalize_message
from app import agent,ai_models
from fastapi import HTTPException

class Response:
    def __init__(self,body,headers=None,size=3):self.body=body;self.headers=headers or {};self.size=size
    def iter_content(self,size):
        for offset in range(0,len(self.body),self.size):yield self.body[offset:offset+self.size]

def event(delta,finish=None):
    return ('data: '+json.dumps({'choices':[{'delta':delta,'finish_reason':finish}]},ensure_ascii=False)+'\r\n\r\n').encode()

@pytest.mark.parametrize('headers',[{}, {'content-type':'text/event-stream'},{'Content-Type':'application/json'}])
def test_stream_detection_and_unterminated_final_event(headers):
    response=Response(event({'reasoning_content':'internal'})+event({'content':[{'type':'text','text':'응답'}]},'stop').rstrip()+b'\n\ndata: [DONE]',headers)
    result=read_completion(response,5)['choices'][0]['message']
    assert result['content']=='응답' and result['reasoning_content']=='internal'

def test_multiline_sse_data_and_repeated_tool_identity():
    body=b'data: {"choices":\ndata: [{"delta":{"content":"ok"}}]}\n\n'
    body+=event({'tool_calls':[{'index':0,'id':'call_1','function':{'name':'describe_screen','arguments':'{'}}]})
    body+=event({'tool_calls':[{'index':0,'id':'call_1','function':{'name':'describe_screen','arguments':'}'}}]},'tool_calls')
    call=read_completion(Response(body),5)['choices'][0]['message']['tool_calls'][0]
    assert call=={'id':'call_1','type':'function','function':{'name':'describe_screen','arguments':'{}'}}

def test_json_text_blocks_and_truncated_stream():
    body=json.dumps({'choices':[{'message':{'content':[{'type':'text','text':'first'},{'type':'output_text','text':' second'}]}}]}).encode()
    message=read_completion(Response(body,{'Content-Type':'text/event-stream'}),5)['choices'][0]['message']
    assert normalize_message(message)['content']=='first second'
    with pytest.raises(ValueError,match='Incomplete'):read_completion(Response(event({'content':'partial'})),5)
    with pytest.raises(ValueError):read_completion(Response(b'<html>secret-token</html>'),5)

@pytest.mark.parametrize('rejected',[True,False])
def test_only_explicit_stream_rejection_retries_once(monkeypatch,rejected):
    monkeypatch.setattr('app.ai_usage.reserve',lambda:None)
    calls=[]
    def request(config,payload,**kw):
        calls.append(payload)
        if len(calls)==1:raise ai_models.ProviderFailure(400,b'stream is not supported' if rejected else b'secret-key invalid model')
        return {'choices':[{'message':{'content':'ok'},'finish_reason':'stop'}]}
    monkeypatch.setattr(ai_models,'provider_post',request)
    token=agent._ACTIVE_MODEL.set({'id':'test','model':'test','timeout_seconds':5})
    try:
        if rejected:
            assert agent.provider([],[],time.monotonic()+5)['content']=='ok'
            assert [p['stream'] for p in calls]==[True,False]
        else:
            with pytest.raises(HTTPException) as error:agent.provider([],[],time.monotonic()+5)
            assert 'secret-key' not in error.value.detail and len(calls)==1
    finally:agent._ACTIVE_MODEL.reset(token)

@pytest.mark.parametrize('payload',[
 {'choices':[1]}, {'choices':{}}, {'choices':[{'delta':1}]},
 {'choices':[{'delta':{'tool_calls':[1]}}]},
 {'choices':[{'delta':{'tool_calls':[{'function':1}]}}]},
 {'choices':[{'delta':{'tool_calls':'bad'}}]},
 {'choices':[{'message':1}]},
])
@pytest.mark.parametrize('stream',[True,False])
def test_malformed_nested_provider_shapes_are_normalized(payload,stream):
    body=json.dumps(payload).encode()
    if stream:body=b'data: '+body+b'\n\ndata: [DONE]\n\n'
    with pytest.raises(ValueError):read_completion(Response(body),5)
