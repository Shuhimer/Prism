"""Real streaming HTTP requests: total runtime may exceed the inactivity budget."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from app import agent,ai_models,storage
from fastapi import HTTPException


@pytest.fixture(autouse=True)
def isolated_catalog(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    with storage.use_catalog(tmp_path/'stream.sqlite'):
        yield


@pytest.fixture
def provider_server():
    state={'events':[],'payload':None,'closed':threading.Event()}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            state['payload']=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
            try:
                for delay,data in state['events']:
                    time.sleep(delay);self.wfile.write(data);self.wfile.flush()
            except (BrokenPipeError,ConnectionResetError):pass
            finally:state['closed'].set()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    yield state,f'http://127.0.0.1:{server.server_port}/v1'
    server.shutdown();server.server_close();thread.join(timeout=2)


def event(delta,finish=None):
    return ('data: '+json.dumps({'choices':[{'index':0,'delta':delta,'finish_reason':finish}]})+'\n\n').encode()


@pytest.mark.parametrize('registered',[False,True])
def test_live_content_reasoning_and_tools_extend_deadline(provider_server,monkeypatch,registered):
    state,url=provider_server
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS','127.0.0.1');monkeypatch.setenv('NO_PROXY','127.0.0.1')
    monkeypatch.setattr('app.ai_usage.reserve',lambda:None)
    config={'base_url':url,'api_key':'test','model':'test','timeout_seconds':.5}
    if registered:
        monkeypatch.setattr(ai_models,'probe',lambda config:{'vision_status':'unknown'})
        model=ai_models.create_model(ai_models.ModelSettings(name='Stream fixture',base_url=url,model='test',timeout_seconds=1))
        config={**ai_models.resolve_model(model['id']),'timeout_seconds':.5}
    state['events']=[(.15,event({'reasoning_content':'thinking'})),(.15,event({'content':'Hello '})),(.15,event({'content':'world'})),(.15,event({'tool_calls':[{'index':0,'id':'call1','function':{'name':'describe_screen','arguments':'{'}}]})),(.15,event({'tool_calls':[{'index':0,'function':{'arguments':'}'}}]},'tool_calls')),(0,b'data: [DONE]\n\n')]
    token=agent._ACTIVE_MODEL.set(config)
    try:
        started=time.monotonic();result=agent.provider([],[],time.monotonic()+.5)
        assert time.monotonic()-started>.5
        assert state['payload']['stream'] is True
        assert result['content']=='Hello world' and result['reasoning_content']=='thinking'
        assert result['tool_calls'][0]['function']['arguments']=='{}'
    finally:agent._ACTIVE_MODEL.reset(token)


@pytest.mark.parametrize('heartbeat',[False,True])
def test_silent_or_heartbeat_only_stream_times_out(provider_server,monkeypatch,heartbeat):
    state,url=provider_server;monkeypatch.setattr('app.ai_usage.reserve',lambda:None)
    state['events']=[(0,event({'content':'start'}))]+([(.1,b': ping\n\n')]*8 if heartbeat else [(.8,event({'content':'late'}))])
    token=agent._ACTIVE_MODEL.set({'base_url':url,'api_key':'test','model':'test','timeout_seconds':.35})
    try:
        with pytest.raises(HTTPException) as raised:agent.provider([],[],time.monotonic()+.35)
        assert raised.value.status_code==504
    finally:agent._ACTIVE_MODEL.reset(token)


def test_ai_task_has_no_wall_clock_limit():
    from app.cluster.queue import execute_ai,execute,app
    assert app.conf.task_time_limit is None
    assert execute.time_limit>0
    assert execute_ai.time_limit==0 and execute_ai.soft_time_limit==0


def test_dispatch_preserves_normal_limits_but_routes_streaming_ai(monkeypatch):
    from contextlib import nullcontext
    from app.cluster import dispatcher
    class Connection:
        def execute(self,*args):pass
    monkeypatch.setattr(dispatcher.db,'connection',lambda:nullcontext(Connection()))
    rows=[{'kind':kind,'lane':'batch','job_id':str(i),'outbox_id':i,'queue':'prism.batch'} for i,kind in enumerate(['agent_chat','agent_insight','agent_prompts','prepare'])]
    monkeypatch.setattr(dispatcher.scheduling,'dispatch_rows',lambda conn,limit: [rows.pop(0)] if rows else [])
    published=[];monkeypatch.setattr(dispatcher.app,'send_task',lambda *args,**kwargs:published.append((args,kwargs)))
    assert dispatcher.dispatch_once()==4
    assert all(args[0]=='prism.execute_ai' and kwargs['time_limit']==0 for args,kwargs in published[:3])
    assert published[3][0][0]=='prism.execute' and published[3][1]['time_limit']>0


def test_stream_envelope_overhead_does_not_consume_text_budget():
    from app.features.ai_stream import read_completion
    class Response:
        headers={'Content-Type':'text/event-stream'}
        def iter_content(self,size):
            for i in range(80):yield event({'content':'x'})
            yield b'data: [DONE]\n\n'
    assert read_completion(Response(),5,limit=256)['choices'][0]['message']['content']=='x'*80


def test_json_fallback_uses_idle_timeout_while_bytes_keep_arriving(provider_server,monkeypatch):
    state,url=provider_server
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS','127.0.0.1')
    monkeypatch.setenv('NO_PROXY','127.0.0.1')
    body=json.dumps({'choices':[{'message':{'content':'Complete JSON fallback'},'finish_reason':'stop'}]}).encode()
    state['events']=[(.15,body[:20]),(.15,body[20:40]),(.15,body[40:60]),(.15,body[60:])]
    config={'base_url':url,'api_key':'','model':'test','timeout_seconds':.4,'scope':'workspace'}
    started=time.monotonic()
    response=ai_models.provider_post(config,{'model':'test','stream':False},deadline=started+.4)
    assert time.monotonic()-started>.4
    assert response['choices'][0]['message']['content']=='Complete JSON fallback'
