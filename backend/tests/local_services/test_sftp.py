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


def test_sftp_probe_rejects_unknown_host(tmp_path, monkeypatch):
    import paramiko
    import pytest
    from app.features.connections import probes

    monkeypatch.setattr(probes.registry, 'require_cloud_access', lambda entry: None)
    monkeypatch.setattr(probes.registry, 'credential', lambda entry, field, required=True: entry[field])
    with sftp_server(tmp_path) as (port, password, known):
        known.write_text('')
        entry = {'kind': 'sftp', 'host': '127.0.0.1', 'port': port,
                 'username': 'reader', 'password': password, 'known_hosts_path': str(known)}
        with pytest.raises(paramiko.SSHException, match='not found in known_hosts'):
            probes.probe(entry, 5)


def test_sftp_transfer_rejects_unknown_host(client, tmp_path, monkeypatch):
    import time
    import paramiko
    errors = []
    connect = paramiko.SSHClient.connect
    def record_rejection(self, *args, **kwargs):
        try:
            return connect(self, *args, **kwargs)
        except paramiko.SSHException as exc:
            errors.append(str(exc))
            raise
    monkeypatch.setattr(paramiko.SSHClient, "connect", record_rejection)
    with sftp_server(tmp_path) as (port, password, known):
        spec = {'alias': 'qa_untrusted', 'kind': 'sftp', 'settings': {
            'host': '127.0.0.1', 'port': port, 'username': 'reader',
            'root': '/', 'known_hosts_path': str(known)}, 'secrets': {'password': password}}
        assert client.post('/api/admin/connections', json=spec).status_code == 200
        known.write_text('')
        response = client.post('/api/connectors/object', json={
            'connection': 'qa_untrusted', 'key': 'orders.csv', 'name': 'Untrusted SFTP'})
        assert response.status_code == 202
        for _ in range(100):
            result = client.get('/api/jobs/' + response.json()['id']).json()
            if result['status'] in {'failed', 'succeeded', 'cancelled'}:
                break
            time.sleep(.1)
        assert result['status'] == 'failed'
        assert errors and 'not found in known_hosts' in errors[0]
