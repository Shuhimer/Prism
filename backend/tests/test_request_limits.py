"""Exercise the receive boundary without a proxy or a real network socket."""
import asyncio
import json
from fastapi import FastAPI, UploadFile
from app.cluster.auth import WorkspaceMiddleware


def invoke(app, chunks, headers=(), path='/api/datasets'):
    sent=[]
    iterator=iter(chunks)
    async def receive():
        try: body=next(iterator)
        except StopIteration: return {'type':'http.disconnect'}
        return {'type':'http.request','body':body,'more_body':True}
    async def send(message): sent.append(message)
    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST','scheme':'http','path':path,'raw_path':path.encode(),'query_string':b'','headers':list(headers),'client':('127.0.0.1',1),'server':('test',80)}
    asyncio.run(app(scope,receive,send))
    return sent


def test_content_length_rejected_before_application(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_MAX_UPLOAD_BYTES','1')
    async def unreachable(*_): raise AssertionError('body/application must not run')
    sent=invoke(WorkspaceMiddleware(unreachable),[],[(b'content-length',b'2000000')])
    assert sent[0]['status']==413


def test_chunked_multipart_limit_closes_spooled_file(monkeypatch):
    import starlette.formparsers as parsers
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_MAX_UPLOAD_BYTES','1')
    opened=[]
    original=parsers.SpooledTemporaryFile
    def record(*args,**kwargs):
        file=original(*args,**kwargs);opened.append(file);return file
    monkeypatch.setattr(parsers,'SpooledTemporaryFile',record)
    app=FastAPI()
    @app.post('/api/datasets')
    def upload(file: UploadFile): raise AssertionError('endpoint must not run')
    first=b'--boundary\r\nContent-Disposition: form-data; name="file"; filename="x.csv"\r\nContent-Type: text/csv\r\n\r\n'+b'x'*900000
    sent=invoke(WorkspaceMiddleware(app),[first,b'x'*200000],[(b'content-type',b'multipart/form-data; boundary=boundary')])
    assert sent[0]['status']==413
    assert opened and all(file.closed for file in opened)
    assert '허용' in json.loads(sent[1]['body'])['detail']


def test_legacy_analyze_and_json_are_bounded(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('PRISM_MAX_REQUEST_BYTES','4')
    async def consume(scope,receive,send):
        while True: await receive()
    assert invoke(WorkspaceMiddleware(consume),[],[(b'content-length',str(7*1024**2).encode())],'/api/analyze')[0]['status']==413
    assert invoke(WorkspaceMiddleware(consume),[b'123',b'45'],[], '/api/dashboards/a')[0]['status']==413


def test_worker_stops_native_execution_when_lease_is_lost(tmp_path):
    """The heartbeat thread must capture the task request from its owning thread."""
    import os
    import subprocess
    import sys
    code = '''
import time
from app.cluster import queue,repository,operations
repository.claim=lambda identifier: {'id':identifier,'actor':'alice','workspace':'team','attempt':1,'kind':'demo','payload':{}}
repository.heartbeat=lambda *args: False
repository.finish=lambda *args,**kwargs: print('published',flush=True)
operations.execute=lambda *args: time.sleep(20)
queue.execute.push_request(called_directly=False,is_eager=False)
print('started',flush=True)
queue.execute.run('test-job')
print('finished',flush=True)
'''
    env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(tmp_path),'PRISM_JOB_LEASE_SECONDS':'3'}
    result=subprocess.run([sys.executable,'-c',code],env=env,capture_output=True,text=True,timeout=8)
    assert result.returncode==0
    assert result.stdout.strip()=='started'


def test_idle_upload_timeout_closes_spooled_file(monkeypatch):
    import starlette.formparsers as parsers
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('PRISM_UPLOAD_IDLE_TIMEOUT_SECONDS','.01')
    opened=[]; original=parsers.SpooledTemporaryFile
    def record(*args,**kwargs):
        file=original(*args,**kwargs);opened.append(file);return file
    monkeypatch.setattr(parsers,'SpooledTemporaryFile',record)
    app=FastAPI()
    @app.post('/api/datasets')
    def upload(file: UploadFile): raise AssertionError('endpoint must not run')
    sent=[]; first=True
    async def receive():
        nonlocal first
        if first:
            first=False
            return {'type':'http.request','body':b'--b\r\nContent-Disposition: form-data; name="file"; filename="x.csv"\r\n\r\nx','more_body':True}
        await asyncio.sleep(1)
    async def send(message): sent.append(message)
    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST','scheme':'http','path':'/api/datasets','raw_path':b'/api/datasets','query_string':b'','headers':[(b'content-type',b'multipart/form-data; boundary=b')],'client':('127.0.0.1',1),'server':('test',80)}
    asyncio.run(WorkspaceMiddleware(app)(scope,receive,send))
    assert sent[0]['status']==408
    assert opened and all(file.closed for file in opened)


def test_total_upload_timeout_even_when_each_chunk_is_timely(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('PRISM_UPLOAD_IDLE_TIMEOUT_SECONDS','1')
    monkeypatch.setenv('PRISM_UPLOAD_TOTAL_TIMEOUT_SECONDS','.025')
    sent=[]
    async def receive():
        await asyncio.sleep(.01)
        return {'type':'http.request','body':b'x','more_body':True}
    async def send(message): sent.append(message)
    async def consume(scope,receive,send):
        while True: await receive()
    scope={'type':'http','method':'POST','path':'/api/datasets','headers':[]}
    asyncio.run(WorkspaceMiddleware(consume)(scope,receive,send))
    assert sent[0]['status']==408
