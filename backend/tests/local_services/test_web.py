"""Actual HTTPS GET/HEAD, TLS verification and paged bearer-authenticated REST."""
import json
from http.server import BaseHTTPRequestHandler
from ..support.local_services import job
from ..support.local_protocols import https_server


def test_https_and_rest_real_transports(client,tmp_path,monkeypatch):
    calls=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_HEAD(self):self.send_response(200);self.end_headers()
        def do_GET(self):
            calls.append(self.path)
            if self.path.startswith('/api/orders'):
                if self.headers.get('Authorization')!='Bearer local-qa-token':self.send_error(401);return
                value={'items':[{'id':3,'amount':3.5}]} if 'cursor=second' in self.path else {'items':[{'id':1,'amount':1.5},{'id':2,'amount':2.5}],'next_cursor':'second'}
                body=json.dumps(value).encode();kind='application/json'
            elif self.path=='/files/orders.csv':body=b'id,amount\n1,1.5\n2,2.5\n';kind='text/csv'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    with https_server(tmp_path,Handler) as (base,cert):
        monkeypatch.setenv('REQUESTS_CA_BUNDLE',str(cert))
        spec={'alias':'qa_https','kind':'https','settings':{'base_url':base,'prefix':'files'}}
        response=client.post('/api/admin/connections',json=spec);assert response.status_code==200
        job(client,client.post('/api/admin/connections/qa_https/test',json={'revision':response.json()['revision']}))
        value=job(client,client.post('/api/connectors/object',json={'connection':'qa_https','key':'orders.csv','name':'HTTPS real data'}))
        assert value['rows']==2
        spec={'alias':'qa_rest','kind':'rest','settings':{'base_url':base+'/api','tables':['orders'],'resources':{'orders':'/orders'},'max_pages':3},'secrets':{'token':'local-qa-token'}}
        response=client.post('/api/admin/connections',json=spec);assert response.status_code==200
        assert 'local-qa-token' not in client.get('/api/admin/connections').text
        job(client,client.post('/api/admin/connections/qa_rest/test',json={'revision':response.json()['revision']}))
        value=job(client,client.post('/api/connectors/table',json={'connection':'qa_rest','table':'orders','name':'REST actual pagination'}))
        assert value['rows']==3 and any('cursor=second' in path for path in calls)
        assert client.post('/api/connectors/table',json={'connection':'qa_rest','table':'unregistered','name':'bad'}).status_code==403
