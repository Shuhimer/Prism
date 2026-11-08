import json
from datetime import datetime,timezone,timedelta
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app import accounts,assets,activity,storage,report_delivery as reports
from app.main import app
from app.cluster.context import scope

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    monkeypatch.setenv('PRISM_SMTP_ENCRYPTION_KEY',Fernet.generate_key().decode())
    with TestClient(app) as client:yield client

def smtp(client):
    return client.put('/api/admin/smtp',json={'host':'smtp.example.com','sender':'report@example.com','password':'not-in-responses'})
def schedule(client):
    assets.save_local('board','My report',[{'id':'note','kind':'markdown','content':'# Report'}],None)
    result=client.put('/api/report-schedules/schedule',json={'name':'Daily','board_id':'board','recipients':['analyst@example.com'],'enabled':False})
    assert result.status_code==200,result.text
    return result.json()

def test_smtp_secrets_roles_and_schedule_ownership(client):
    assert smtp(client).status_code==200
    assert 'not-in-responses' not in client.get('/api/admin/smtp').text
    with accounts.connection() as conn:
        value=reports.execute(conn,'SELECT credential FROM prism_smtp').fetchone()['credential']
        assert value!='not-in-responses' and reports.cipher().decrypt(value.encode())==b'not-in-responses'
    saved=schedule(client)
    assert client.put('/api/report-schedules/schedule',json={k:v for k,v in saved.items() if k not in {'id','owner','next_due_at'}}).status_code==200
    with scope('other','local'):
        accounts.me()
        with pytest.raises(HTTPException):reports.get_smtp()
        with accounts.connection() as conn:
            with pytest.raises(HTTPException):reports.own(conn,'schedule')
    assert client.put('/api/report-schedules/evil',json={'name':'Bad','board_id':'board','recipients':['a@example.com\r\nBcc: b@example.com']}).status_code==422

def test_daily_timezone_and_dst():
    spec={'frequency':'daily','timezone':'Asia/Seoul','time_of_day':'09:00'}
    assert reports.next_due(spec,datetime(2026,1,1,23,0,tzinfo=timezone.utc))=='2026-01-02T00:00:00+00:00'
    assert reports.next_due(spec,datetime(2026,1,2,0,0,tzinfo=timezone.utc))=='2026-01-03T00:00:00+00:00'

def test_delivery_has_no_automatic_resend_after_uncertain_smtp(client,monkeypatch):
    smtp(client);schedule(client)
    from app import report_capture
    monkeypatch.setattr(report_capture,'capture',lambda *_:(b'PNG',[]))
    sent=[]
    class SMTP:
        def __init__(self,*a,**k):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def starttls(self,**k):pass
        def send_message(self,msg):sent.append(msg);raise OSError('Disconnect after DATA')
    monkeypatch.setattr(reports.smtplib,'SMTP',SMTP)
    with accounts.connection(write=True) as conn:identifier=reports.enqueue(conn,reports.own(conn,'schedule'))
    assert reports.run(identifier)['status']=='unknown'
    assert len(sent)==1
    with pytest.raises(HTTPException):reports.run(identifier)
    assert len(sent)==1
    assert 'Disconnect' not in str(reports.deliveries(offset=0,all_users=False))

def test_capture_failure_does_not_send_and_retention_deletes_only_terminal(client,monkeypatch):
    smtp(client);schedule(client)
    from app import report_capture
    def fail(*_):raise RuntimeError('sensitive-error')
    monkeypatch.setattr(report_capture,'capture',fail)
    with accounts.connection(write=True) as conn:identifier=reports.enqueue(conn,reports.own(conn,'schedule'))
    assert reports.run(identifier)['status']=='failed'
    with accounts.connection(write=True) as conn:queued=reports.enqueue(conn,reports.own(conn,'schedule'))
    report=activity.collect(apply=True,instant=activity.now()+timedelta(days=100))
    assert report['deleted']['prism_report_deliveries']==1
    with accounts.connection() as conn:assert reports.execute(conn,'SELECT status FROM prism_report_deliveries WHERE id=?',(queued,)).fetchone()['status']=='queued'


def test_real_smtp_transport_and_single_send(client,monkeypatch):
    import socketserver,threading
    from app import report_capture
    messages=[]
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.wfile.write(b'220 local-test ESMTP\r\n')
            while True:
                command=self.rfile.readline()
                if not command:return
                verb=command.split(b' ',1)[0].strip().upper()
                if verb in {b'EHLO',b'HELO'}:self.wfile.write(b'250 local-test\r\n')
                elif verb==b'DATA':
                    self.wfile.write(b'354 End with dot\r\n');data=[]
                    while True:
                        line=self.rfile.readline()
                        if line in {b'.\r\n',b''}:break
                        data.append(line)
                    messages.append(b''.join(data));self.wfile.write(b'250 accepted\r\n')
                elif verb==b'QUIT':self.wfile.write(b'221 bye\r\n');return
                else:self.wfile.write(b'250 ok\r\n')
    server=socketserver.TCPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        monkeypatch.setenv('PRISM_SMTP_ALLOW_PLAINTEXT','1')
        response=client.put('/api/admin/smtp',json={'host':'127.0.0.1','port':server.server_address[1],'security':'plain','sender':'reports@example.com'})
        assert response.status_code==200,response.text
        assert client.post('/api/admin/smtp/check').json()=={'connected':True,'message_sent':False}
        assert messages==[]
        schedule(client)
        monkeypatch.setattr(report_capture,'capture',lambda *_:(b'PNG-attachment',[]))
        with accounts.connection(write=True) as conn:identifier=reports.enqueue(conn,reports.own(conn,'schedule'))
        assert reports.run(identifier)['status']=='sent'
        assert reports.run(identifier)['status']=='sent'
        assert len(messages)==1 and b'dashboard.png' in messages[0]
    finally:server.shutdown();server.server_close();thread.join(timeout=2)


@pytest.mark.parametrize('language',['en','ja','ar'])
def test_real_browser_capture(client,monkeypatch,tmp_path,language):
    import os
    from pathlib import Path
    if os.environ.get('PRISM_RUN_BROWSER_TESTS')!='1':pytest.skip('Set PRISM_RUN_BROWSER_TESTS=1 with Chromium and built frontend')
    from app import report_capture
    monkeypatch.setenv('PRISM_STATIC_DIR',str(Path(__file__).resolve().parents[3]/'frontend/dist'))
    uploaded=client.post('/api/datasets',files={'file':('demo.csv',b'group,value\nA,10\nB,20\nC,30\n','text/csv')})
    assert uploaded.status_code==200,uploaded.text
    dataset=uploaded.json()['id']
    widgets=[{'id':'chart','kind':'chart','datasetId':dataset,'config':{'kind':'bar','title':'Group totals','x':'group','y':'value','aggregation':'sum'},'placed':True,'layout':{'x':0,'y':0,'w':700,'h':400,'z':1}},
             {'id':'table','kind':'table','datasetId':dataset,'config':{'title':'Details'},'tableColumns':['group','value'],'placed':True,'layout':{'x':720,'y':0,'w':600,'h':400,'z':2}}]
    board={'id':'capture','name':'Report capture test','revision':1,'widgets':widgets}
    theme='dark' if language=='ja' else 'light'
    png,freshness=report_capture.capture(board,theme=theme,language=language,timezone='America/New_York')
    from PIL import Image
    import io
    corner=Image.open(io.BytesIO(png)).convert('RGB').getpixel((0,0))
    assert (max(corner)<80) if theme=='dark' else (min(corner)>180)
    assert png.startswith(b'\x89PNG') and len(png)>10000 and freshness==[]
    (tmp_path/'capture.png').write_bytes(png)


def test_report_preserves_saved_language_and_timezone_after_profile_change(client,monkeypatch):
    smtp(client);saved=schedule(client)
    body={k:v for k,v in saved.items() if k not in {'id','owner','next_due_at'}}
    body.update(language='ja',timezone='America/New_York')
    assert client.put('/api/report-schedules/schedule',json=body).status_code==200
    profile=client.get('/api/me').json()
    profile['preferences'].update(language='de',timezone='Europe/Berlin')
    assert client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).status_code==200
    from app import report_capture
    captured=[]
    monkeypatch.setattr(report_capture,'capture',lambda *args:captured.append(args) or (b'PNG',[]))
    class SMTP:
        def __init__(self,*a,**k):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def starttls(self,**k):pass
        def send_message(self,msg):return {}
    monkeypatch.setattr(reports.smtplib,'SMTP',SMTP)
    with accounts.connection(write=True) as conn:identifier=reports.enqueue(conn,reports.own(conn,'schedule'))
    assert reports.run(identifier)['status']=='sent'
    assert captured[0][2:]==('ja','America/New_York')


def test_busy_due_schedules_do_not_hide_ready_schedule(client,monkeypatch):
    schedule(client)
    launched=[]
    monkeypatch.setattr(reports,'start_local',launched.append)
    old=(activity.now()-timedelta(hours=2)).isoformat()
    recent=(activity.now()-timedelta(hours=1)).isoformat()
    with accounts.connection(write=True) as conn:
        template=reports.own(conn,'schedule')
        for index in range(21):
            identifier=f'due-{index}'
            reports.execute(conn,'INSERT INTO prism_report_schedules VALUES (?,?,?,?,?,?,?,?)',
                (identifier,template['workspace'],template['owner'],template['board_id'],template['settings'],old if index<20 else recent,1,1))
            if index<20:
                reports.enqueue(conn,reports.own(conn,identifier))
    reports.tick()
    assert len(launched)==1
    with accounts.connection() as conn:
        delivery=reports.execute(conn,'SELECT schedule_id FROM prism_report_deliveries WHERE id=?',(launched[0],)).fetchone()
    assert delivery['schedule_id']=='due-20'


def test_admin_transfer_checks_revision_recipients_and_active_owner(client,monkeypatch):
    saved=schedule(client)
    with scope('new-owner','local'):accounts.me()
    # Local installation has no external account ACL. Isolate the edit-access
    # boundary here; real workspace grants are covered by cluster share tests.
    checked=[];original=assets.board
    def edit_access(conn,identifier,action='view',**kw):
        if action=='edit' and reports.identity().subject=='new-owner':checked.append(identifier);return {'id':identifier}
        return original(conn,identifier,action,**kw)
    monkeypatch.setattr(assets,'board',edit_access)
    request={'owner':'new-owner','revision':saved['revision'],'recipients_confirmed':False}
    assert client.post('/api/admin/report-schedules/schedule/transfer',json=request).status_code==422
    request['recipients_confirmed']=True
    result=client.post('/api/admin/report-schedules/schedule/transfer',json=request)
    assert result.status_code==200,result.text
    assert result.json()['owner']=='new-owner' and not result.json()['enabled']
    assert checked==['board']
    assert client.post('/api/admin/report-schedules/schedule/transfer',json=request).status_code==409
    assert client.get('/api/report-schedules').json()==[]
    with scope('new-owner','local'):
        assert reports.schedules()[0]['owner']=='new-owner'
        with pytest.raises(HTTPException):reports.transfer_schedule('schedule',reports.TransferSchedule(owner='local',revision=2,recipients_confirmed=True))


def test_transfer_refuses_active_delivery_missing_edit_access_and_inactive_member(client,monkeypatch):
    saved=schedule(client)
    with scope('candidate','local'):accounts.me()
    request={'owner':'candidate','revision':saved['revision'],'recipients_confirmed':True}
    with accounts.connection(write=True) as conn:delivery=reports.enqueue(conn,reports.own(conn,'schedule'))
    assert client.post('/api/admin/report-schedules/schedule/transfer',json=request).status_code==409
    with accounts.connection(write=True) as conn:reports.execute(conn,"UPDATE prism_report_deliveries SET status='sent' WHERE id=?",(delivery,))
    # Local mode intentionally has no per-user board ACL; inject a denied edit
    # boundary here while preserving the real account/transaction/HTTP path.
    original=assets.board
    def denied(conn,identifier,action='view',**kw):
        if action=='edit' and reports.identity().subject=='candidate':raise HTTPException(403,'Edit access required')
        return original(conn,identifier,action,**kw)
    monkeypatch.setattr(assets,'board',denied)
    assert client.post('/api/admin/report-schedules/schedule/transfer',json=request).status_code==403
    with accounts.connection(write=True) as conn:reports.execute(conn,"UPDATE prism_accounts SET status='suspended' WHERE subject='candidate'")
    assert client.post('/api/admin/report-schedules/schedule/transfer',json=request).status_code==422
    with accounts.connection() as conn:
        assert reports.execute(conn,'SELECT status FROM prism_report_deliveries WHERE id=?',(delivery,)).fetchone()['status']=='sent'
        assert reports.own(conn,'schedule')['revision']==saved['revision']


@pytest.mark.parametrize('changed',[{'host':'other.example.com'},{'port':465},{'security':'ssl'},{'username':'other'}])
def test_smtp_saved_password_cannot_move_to_another_server_or_account(client,changed):
    assert smtp(client).status_code==200
    saved=client.get('/api/admin/smtp').json()
    values={key:value for key,value in saved.items() if key!='password_set'}
    blocked=client.put('/api/admin/smtp',json={**values,**changed})
    assert blocked.status_code==422
    assert client.get('/api/admin/smtp').json()==saved
    explicit=client.put('/api/admin/smtp',json={**values,**changed,'password':'new-test-secret'})
    assert explicit.status_code==200 and explicit.json()['password_set']
    clear={key:value for key,value in explicit.json().items() if key!='password_set'}
    cleared=client.put('/api/admin/smtp',json={**clear,'host':'anonymous.example.com','password':''})
    assert cleared.status_code==200 and not cleared.json()['password_set']

def test_smtp_password_keeps_same_identity_case_and_sender_changes(client):
    assert smtp(client).status_code==200
    values={key:value for key,value in client.get('/api/admin/smtp').json().items() if key!='password_set'}
    result=client.put('/api/admin/smtp',json={**values,'host':values['host'].upper(),'sender':'new-sender@example.com'})
    assert result.status_code==200 and result.json()['password_set']
