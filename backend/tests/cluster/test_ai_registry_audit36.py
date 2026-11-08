"""AI registry isolation and saved-token discovery through two real JWT API pods.

Requires API startup PRISM_AI_ALLOWED_HOSTS=127.0.0.1 and a shared disposable
PRISM_AI_ENCRYPTION_KEY. All provider traffic stays on a local fixture server.
"""
import json,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from uuid import uuid4
from app.cluster import db


def test_registry_personal_workspace_and_discovery_token_boundaries(cluster):
    seen=[]
    class Provider(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            self.rfile.read(int(self.headers.get('Content-Length','0')))
            self.reply({'choices':[{'message':{'content':'A text-only test provider'}}]})
        def do_GET(self):
            seen.append((self.path,self.headers.get('Authorization')))
            self.reply({'data':[{'id':'local-fixture-model'}]})
        def reply(self,payload):
            raw=json.dumps(payload).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    provider=ThreadingHTTPServer(('127.0.0.1',0),Provider);thread=threading.Thread(target=provider.serve_forever,daemon=True);thread.start()
    workspace='ai-registry-'+uuid4().hex;url=f'http://127.0.0.1:{provider.server_port}/v1';secret='synthetic-disposable-discovery-token'
    try:
        with cluster['client'](workspace) as admin,cluster['client'](workspace,18081) as alice,cluster['client'](workspace) as bob,cluster['client']('other-'+workspace) as other:
            alice.headers['Authorization']='Bearer '+cluster['token'](workspace,'alice');bob.headers['Authorization']='Bearer '+cluster['token'](workspace,'bob')
            assert admin.get('/api/me').status_code==200
            with db.connection() as conn:conn.execute("UPDATE prism_accounts SET role='admin' WHERE workspace=%s AND subject='user'",(workspace,))
            personal=alice.post('/api/ai-models',json={'name':'Alice provider','model':'local-fixture-model','base_url':url,'api_key':secret,'text_only':True});assert personal.status_code==201,personal.text
            personal_id=personal.json()['id']
            shared=admin.post('/api/ai-models',json={'name':'Workspace provider','scope':'workspace','model':'local-fixture-model','base_url':url,'text_only':True});assert shared.status_code==201,shared.text
            shared_id=shared.json()['id']
            a=alice.get('/api/ai-models');b=bob.get('/api/ai-models');assert {m['id'] for m in a.json()['models']}=={personal_id,shared_id};assert {m['id'] for m in b.json()['models']}=={shared_id};assert other.get('/api/ai-models').json()['models']==[]
            assert secret not in a.text and secret not in b.text
            assert bob.delete('/api/ai-models/'+personal_id).status_code==404
            assert bob.put('/api/ai-models/'+shared_id,json={'name':'Blocked','scope':'workspace','base_url':url,'model':'x'}).status_code==403
            before=len(seen);assert bob.post('/api/ai-models/discover',json={'base_url':url,'model_id':personal_id}).status_code==404;assert len(seen)==before
            assert alice.post('/api/ai-models/discover',json={'base_url':url,'model_id':shared_id}).status_code==403
            same=alice.post('/api/ai-models/discover',json={'base_url':url,'model_id':personal_id});assert same.status_code==200,same.text;assert seen[-1]==('/v1/models','Bearer '+secret)
            changed=alice.post('/api/ai-models/discover',json={'base_url':url.replace('/v1','/other'),'model_id':personal_id});assert changed.status_code==200,changed.text;assert seen[-1]==('/other/models',None)
            policy=admin.get('/api/ai-models/policy').json();policy.pop('can_manage');policy['allow_personal_models']=False;assert admin.put('/api/ai-models/policy',json=policy).status_code==200
            assert alice.post('/api/ai-models/discover',json={'base_url':url,'model_id':personal_id}).status_code==403
    finally:provider.shutdown();provider.server_close();thread.join(timeout=2)
