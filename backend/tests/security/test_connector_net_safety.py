import socket
import pytest
from fastapi import HTTPException
from app import net_safety


def fake_dns(monkeypatch, mapping):
    def getaddrinfo(host, port, *a, **k):
        value = mapping[host]
        return [(socket.AF_INET6 if ':' in ip else socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, port)) for ip in ([value] if isinstance(value, str) else value)]
    monkeypatch.setattr(socket, 'getaddrinfo', getaddrinfo)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv('PRISM_CONNECTOR_ALLOWED_HOSTS', raising=False)


@pytest.mark.parametrize('ip', ['127.0.0.1', '::1', '10.1.2.3', '192.168.0.5', '169.254.169.254', '::ffff:127.0.0.1', '0.0.0.0', '224.0.0.1', 'fe80::1'])
def test_rejects_non_global(monkeypatch, ip):
    fake_dns(monkeypatch, {'h.example': ip})
    with pytest.raises(HTTPException) as e:
        net_safety.validate_endpoint('https://h.example/x')
    assert e.value.status_code == 422
    assert ip not in e.value.detail and 'public endpoint' in e.value.detail


def test_mixed_records_rejected_and_public_accepted(monkeypatch):
    fake_dns(monkeypatch, {'mix.example': ['93.184.216.34', '10.0.0.1'], 'ok.example': '93.184.216.34'})
    with pytest.raises(HTTPException):
        net_safety.validate_endpoint('https://mix.example')
    assert net_safety.validate_endpoint('https://ok.example')[2] == ['93.184.216.34']


def test_allowlist_host_and_cidr(monkeypatch):
    fake_dns(monkeypatch, {'in.example': '10.1.2.3', 'other.example': '172.16.0.9'})
    monkeypatch.setenv('PRISM_CONNECTOR_ALLOWED_HOSTS', 'in.example, 172.16.0.0/12')
    assert net_safety.validate_endpoint('https://in.example')[2] == ['10.1.2.3']
    assert net_safety.validate_endpoint('https://other.example')[2] == ['172.16.0.9']
    fake_dns(monkeypatch, {'bad.example': '10.9.9.9'})
    with pytest.raises(HTTPException):
        net_safety.validate_endpoint('https://bad.example')


def test_save_time_host_form(monkeypatch):
    for url in ['https://127.0.0.1/', 'https://169.254.169.254/', 'https://localhost/', 'https://[::1]/']:
        with pytest.raises(HTTPException):
            net_safety.validate_host_form(url)
    net_safety.validate_host_form('https://data.example.com/')
    monkeypatch.setenv('PRISM_CONNECTOR_ALLOWED_HOSTS', '10.0.0.0/8')
    net_safety.validate_host_form('http://10.0.0.5:9000')


def test_connection_pinned_and_no_redirect(monkeypatch):
    fake_dns(monkeypatch, {'api.example': '93.184.216.34'})
    seen = {}
    import urllib3.util.connection as uc
    def fake_create(address, *a, **k):
        seen['address'] = address
        raise OSError('stop')
    monkeypatch.setattr(uc, 'create_connection', fake_create)
    with pytest.raises(Exception):
        net_safety.safe_request('GET', 'https://api.example/x', timeout=1)
    assert seen['address'] == ('93.184.216.34', 443)
    # rebinding: second resolution returns a private IP and is refused at connect time
    fake_dns(monkeypatch, {'api.example': '127.0.0.1'})
    seen.clear()
    with pytest.raises(HTTPException):
        net_safety.safe_request('GET', 'https://api.example/x', timeout=1)
    assert not seen


def test_redirects_not_followed(monkeypatch):
    fake_dns(monkeypatch, {'api.example': '93.184.216.34'})
    captured = {}
    import requests
    def request(self, method, url, **kw):
        captured.update(kw)
        raise RuntimeError('stop')
    monkeypatch.setattr(requests.Session, 'request', request)
    with pytest.raises(RuntimeError):
        net_safety.safe_request('GET', 'https://api.example/x', allow_redirects=True)
    assert captured['allow_redirects'] is False


def test_probe_and_fetch_use_safe_helper(monkeypatch):
    from app.features.connections import probes
    import inspect
    from app import connectors, lake_connectors
    assert 'safe_request' in inspect.getsource(probes)
    assert 'safe_request' in inspect.getsource(connectors)
    assert 'safe_session' in inspect.getsource(lake_connectors)
    fake_dns(monkeypatch, {'int.example': '10.0.0.1'})
    with pytest.raises(HTTPException):
        net_safety.safe_request('HEAD', 'https://int.example/')


def test_s3_endpoint_use_time(monkeypatch):
    fake_dns(monkeypatch, {'minio.example': '10.0.0.8'})
    with pytest.raises(HTTPException):
        net_safety.check_s3_endpoint({'endpoint_url': 'http://minio.example:9000'})
    net_safety.check_s3_endpoint({})
