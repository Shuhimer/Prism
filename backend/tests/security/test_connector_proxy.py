import select
import socket
import threading
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

import pytest
import requests
from fastapi import HTTPException

from app import s3_connector
from app.net_safety import safe_request

from ..support.local_protocols import https_server


@pytest.fixture
def tunnel(monkeypatch, tmp_path):
    seen = {'connect': [], 'origin': []}
    proxy_mode = {'response': 'success'}
    secret = 'reader:test-password'
    basic = 'Basic cmVhZGVyOnRlc3QtcGFzc3dvcmQ='
    wait = threading.Event()

    class Origin(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            seen['origin'].append((self.headers['Host'], self.headers.get('Proxy-Authorization')))
            if self.path == '/redirect':
                self.send_response(302)
                self.send_header('Location', 'https://denied.example/private')
            else:
                self.send_response(200)
            self.end_headers()

    class Proxy(BaseHTTPRequestHandler):
        def do_CONNECT(self):
            auth = self.headers.get('Proxy-Authorization')
            seen['connect'].append((self.path, self.headers.get('Host'), auth))
            if proxy_mode['response'] == 'timeout':
                wait.wait(2)
                return
            if proxy_mode['response'] == 'reject' or auth != basic:
                self.send_response(407, f'Invalid authorization {secret} {auth}')
                self.end_headers()
                return
            host, port = self.path.rsplit(':', 1)
            with socket.create_connection((host, int(port)), timeout=1) as upstream:
                self.send_response(200)
                self.end_headers()
                channels = {self.connection: upstream, upstream: self.connection}
                try:
                    while ready := select.select(list(channels), [], [], 1)[0]:
                        for source in ready:
                            data = source.recv(65536)
                            if not data:
                                return
                            channels[source].sendall(data)
                except OSError:
                    return

    monkeypatch.setenv('PRISM_CONNECTOR_ALLOWED_HOSTS', '127.0.0.1')
    monkeypatch.setenv('PRISM_CONNECTOR_PROXY_SECRET_ENV', 'TEST_CONNECTOR_PROXY_AUTH')
    monkeypatch.setenv('TEST_CONNECTOR_PROXY_AUTH', '{"username":"reader","password":"test-password"}')
    monkeypatch.delenv('PRISM_CONNECTOR_PROXY_BYPASS', raising=False)
    original_dns = socket.getaddrinfo

    def lookup(host, port, *args, **kwargs):
        host = {'localhost': '127.0.0.1', 'denied.example': '127.0.0.2'}.get(host, host)
        return original_dns(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, 'getaddrinfo', lookup)

    origin_dir, proxy_dir = tmp_path / 'origin', tmp_path / 'proxy'
    origin_dir.mkdir()
    proxy_dir.mkdir()
    with https_server(origin_dir, Origin, ip_addresses=()) as (origin, origin_ca):
        with https_server(proxy_dir, Proxy) as (proxy, proxy_ca):
            monkeypatch.setenv('SSL_CERT_FILE', str(proxy_ca))
            monkeypatch.setenv('PRISM_CONNECTOR_PROXY_URL', proxy)
            try:
                yield origin.replace('127.0.0.1', 'localhost'), origin_ca, seen, proxy_mode
            finally:
                wait.set()


def test_proxy_pins_connect_preserves_origin_tls_and_ignores_redirect(tunnel):
    url, ca, seen, _ = tunnel
    with safe_request('GET', url + '/redirect', timeout=2, verify=str(ca)) as result:
        assert result.status_code == 302
    authority = urlsplit(url).netloc
    ip_authority = authority.replace('localhost', '127.0.0.1')
    assert seen['connect'] == [(ip_authority, ip_authority, 'Basic cmVhZGVyOnRlc3QtcGFzc3dvcmQ=')]
    assert seen['origin'] == [(authority, None)]


@pytest.mark.parametrize('bypass', ['localhost', '.localhost', '127.0.0.0/24'])
def test_proxy_bypass_still_uses_destination_policy(tunnel, monkeypatch, bypass):
    url, ca, seen, _ = tunnel
    monkeypatch.setenv('PRISM_CONNECTOR_PROXY_BYPASS', bypass)
    with safe_request('GET', url, timeout=2, verify=str(ca)) as result:
        assert result.status_code == 200
    monkeypatch.setenv('PRISM_CONNECTOR_PROXY_BYPASS', 'denied.example')
    with pytest.raises(HTTPException, match='Use a public endpoint'):
        safe_request('GET', url.replace('localhost', 'denied.example'), timeout=2, verify=str(ca))
    assert len(seen['origin']) == 1
    assert seen['connect'] == []


@pytest.mark.parametrize('mode', ['reject', 'timeout'])
def test_proxy_failure_has_no_direct_fallback_or_credentials(tunnel, mode, caplog):
    url, ca, seen, proxy_mode = tunnel
    proxy_mode['response'] = mode
    with pytest.raises(requests.exceptions.RequestException) as error:
        safe_request('GET', url, timeout=0.25, verify=str(ca))
    reported = str(error.value) + caplog.text
    assert 'test-password' not in reported
    assert 'cmVhZGVyOnRlc3QtcGFzc3dvcmQ=' not in reported
    assert 'tunnel' in str(error.value).lower()
    assert len(seen['connect']) == 1
    assert seen['origin'] == []


def test_proxy_blocks_unsupported_configuration(tunnel, monkeypatch):
    url, ca, seen, _ = tunnel
    with pytest.raises(HTTPException, match='requires an HTTPS destination'):
        safe_request('GET', url.replace('https:', 'http:'), timeout=1)
    monkeypatch.setenv('PRISM_CONNECTOR_PROXY_URL', 'http://reader:password@proxy.example')
    with pytest.raises(HTTPException, match='proxy configuration is invalid') as error:
        safe_request('GET', url, timeout=1, verify=str(ca))
    assert 'password' not in str(error.value)
    assert seen == {'origin': [], 'connect': []}


def test_s3_uses_proxy_without_changing_signed_authority(tunnel, monkeypatch):
    url, ca, seen, _ = tunnel
    monkeypatch.setenv('AWS_CA_BUNDLE', str(ca))
    monkeypatch.setattr(s3_connector, 'aws_credentials', lambda entry: {
        'aws_access_key_id': 'test-access', 'aws_secret_access_key': 'test-secret',
    })
    with s3_connector.s3_client({'endpoint_url': url}, 2, max_attempts=0) as client:
        client.head_object(Bucket='test-bucket', Key='key')
    authority = urlsplit(url).netloc
    assert seen['connect'][0][0] == authority.replace('localhost', '127.0.0.1')
    assert seen['origin'] == [(authority, None)]
