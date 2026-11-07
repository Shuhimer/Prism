"""Actual STARTTLS, real report browser rendering, MIME attachment and scheduler."""
import os,time
from email.parser import BytesParser
from email import policy
from pathlib import Path
from app import report_delivery as reports
from ..support.local_services import job,eventually
from ..support.local_protocols import smtp_tls

ROOT=Path(__file__).resolve().parents[3]
def test_tls_smtp_report_and_due_schedule(client,tmp_path,monkeypatch):
    monkeypatch.setenv('PRISM_STATIC_DIR',str(ROOT/'frontend/dist'))
    monkeypatch.setenv('PRISM_CHROMIUM_PATH','/usr/bin/chromium')
    with smtp_tls(tmp_path) as (port,messages,cert):
        monkeypatch.setenv('SSL_CERT_FILE',str(cert))
        settings=client.put('/api/admin/smtp',json={'host':'127.0.0.1','port':port,'security':'starttls','sender':'reports@prism.test'})
        assert settings.status_code==200
        assert client.post('/api/admin/smtp/check').json()=={'connected':True,'message_sent':False}
        assert not messages
        dataset=job(client,client.post('/api/datasets',files={'file':('sales.csv',b'region,revenue\nSeoul,100\nTokyo,200\nBerlin,150\nSeoul,50\n')}))
        config={'kind':'bar','title':'Local QA revenue','x':'region','y':'revenue','aggregation':'sum'}
        widgets=[{'id':'sales','kind':'chart','datasetId':dataset['id'],'config':config,'placed':True,'layout':{'x':0,'y':0,'w':650,'h':350,'z':1}},{'id':'table','kind':'table','datasetId':dataset['id'],'config':config,'tableColumns':['region','revenue'],'placed':True,'layout':{'x':670,'y':0,'w':650,'h':350,'z':2}}]
        assert client.put('/api/dashboards/mail-qa',json={'name':'Local TLS mail report','widgets':widgets}).status_code==200
        schedule={'name':'Actual local SMTP report','board_id':'mail-qa','recipients':['analyst@prism.test'],'frequency':'interval','interval_minutes':5,'timezone':'Asia/Seoul','language':'ko','enabled':True}
        response=client.put('/api/report-schedules/mail-qa',json=schedule);assert response.status_code==200
        identifier=client.post('/api/report-schedules/mail-qa/send').json()['delivery_id']
        def sent():
            rows=client.get('/api/report-deliveries').json()
            row=next(row for row in rows if row['id']==identifier)
            assert row['status']=='sent',row['status']
            return row
        eventually(sent,90)
        assert len(messages)==1
        message=BytesParser(policy=policy.default).parsebytes(messages[0]);image=next(message.iter_attachments())
        assert image.get_filename()=='dashboard.png'
        png=image.get_payload(decode=True);assert png.startswith(b'\x89PNG\r\n\x1a\n') and len(png)>10000
        (tmp_path/'actual-dashboard.png').write_bytes(png)
        assert reports.run(identifier)['status']=='sent' and len(messages)==1
        # Keep an actual five-minute schedule pending while other services are tested.
        deadline=time.monotonic()+340
        while len(messages)<2 and time.monotonic()<deadline:
            reports.tick();time.sleep(.5)
        assert len(messages)==2,'The five-minute scheduled report did not arrive'
        updated=client.get('/api/report-schedules').json()[0]
        assert updated['next_due_at']>response.json()['next_due_at']
