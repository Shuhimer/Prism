"""Actual SSH authentication, pinned host key, SFTP metadata and file transfer."""
from ..support.local_services import job
from ..support.local_protocols import sftp_server


def test_sftp_pinned_transfer(client,tmp_path):
    reports=tmp_path/'reports';reports.mkdir();(reports/'orders.csv').write_bytes(b'id,amount\n1,10.5\n2,20.5\n')
    with sftp_server(tmp_path) as (port,password,known):
        spec={'alias':'qa_sftp','kind':'sftp','settings':{'host':'127.0.0.1','port':port,'username':'reader','root':'/reports','known_hosts_path':str(known)},'secrets':{'password':password}}
        response=client.post('/api/admin/connections',json=spec);assert response.status_code==200
        assert password not in client.get('/api/admin/connections').text
        job(client,client.post('/api/admin/connections/qa_sftp/test',json={'revision':response.json()['revision']}))
        result=job(client,client.post('/api/connectors/object',json={'connection':'qa_sftp','key':'orders.csv','name':'SFTP real transfer'}))
        assert result['rows']==2
