import json
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from app import ai_models as ai


def test_real_http_models_list_optional_bearer_and_redirect_rejection(monkeypatch):
    seen=[]
    class Provider(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            seen.append((self.path,self.headers.get('Authorization')))
            self.rfile.read(int(self.headers['Content-Length']))
            body=json.dumps({'choices':[{'message':{'content':'synthetic reply'}}]}).encode()
            self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            seen.append((self.path,self.headers.get('Authorization')))
            if self.path.startswith('/redirect'):
                self.send_response(302);self.send_header('Location','http://127.0.0.1/elsewhere');self.end_headers();return
            body=json.dumps({'data':[{'id':'text-local'},{'id':'vision-local'}]}).encode()
            self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Provider);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS','127.0.0.1');monkeypatch.setenv('NO_PROXY','127.0.0.1')
    try:
        url=f'http://127.0.0.1:{server.server_port}/v1'
        assert ai.discover_models(ai.DiscoverModels(base_url=url))['models']==['text-local','vision-local']
        ai.discover_models(ai.DiscoverModels(base_url=url,api_key='synthetic-token'))
        assert seen==[('/v1/models',None),('/v1/models','Bearer synthetic-token')]
        import pytest
        from fastapi import HTTPException
        with pytest.raises(HTTPException):ai.discover_models(ai.DiscoverModels(base_url=url.replace('/v1','/redirect')))
        assert len(seen)==3
        response=ai.provider_post({'base_url':url,'timeout_seconds':60}, {'messages':[{'role':'user','content':'hello'}]})
        assert response['choices'][0]['message']['content']=='synthetic reply'
        assert seen[-1]==('/v1/chat/completions',None)
    finally:server.shutdown();server.server_close();thread.join(timeout=2)
