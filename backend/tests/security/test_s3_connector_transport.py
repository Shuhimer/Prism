import socket
from http.server import BaseHTTPRequestHandler
from itertools import repeat

import pytest
from botocore.exceptions import ClientError, HTTPClientError, SSLError

from app import s3_connector
from app.features.connections.probes import probe

from ..support.local_protocols import https_server


@pytest.fixture(autouse=True)
def s3_environment(monkeypatch):
    for key in ('PROXY_URL', 'PROXY_SECRET_ENV', 'PROXY_BYPASS'):
        monkeypatch.delenv(f'PRISM_CONNECTOR_{key}', raising=False)
    monkeypatch.setenv('PRISM_CONNECTOR_ALLOWED_HOSTS', '127.0.0.1')
    monkeypatch.setenv('AWS_EC2_METADATA_DISABLED', 'true')
    monkeypatch.setattr(s3_connector, 'aws_credentials', lambda entry: {
        'aws_access_key_id': 'test-access', 'aws_secret_access_key': 'test-secret',
    })


@pytest.fixture
def s3_server(tmp_path, monkeypatch):
    requests = []
    statuses = iter([200])

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.path, self.headers['Host'], self.headers['Authorization']))
            payload = b'<ListBucketResult/>' if 'list-type=2' in self.path else b'abcdef'
            self.send_response(200)
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_HEAD(self):
            requests.append((self.path, self.headers['Host'], self.headers['Authorization']))
            status = next(statuses, 200)
            self.send_response(status)
            if status == 302:
                self.send_header('Location', 'https://redirect.example/private')
            self.end_headers()

    def set_statuses(values):
        nonlocal statuses
        statuses = iter(values)

    with https_server(tmp_path, Handler, dns_names=('localhost', 'test-bucket.localhost')) as (url, cert):
        monkeypatch.setenv('AWS_CA_BUNDLE', str(cert))
        yield url.replace('127.0.0.1', 'localhost'), requests, set_statuses


def record_dns(monkeypatch, answers):
    original = socket.getaddrinfo
    queries = []

    def lookup(host, port, *args, **kwargs):
        if host in answers:
            queries.append(host)
            host = next(answers[host])
        return original(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, 'getaddrinfo', lookup)
    return queries


@pytest.mark.parametrize(('style', 'authority', 'path'), [
    ('path', 'localhost', '/test-bucket/key'),
    ('virtual', 'test-bucket.localhost', '/key'),
])
def test_s3_preserves_routed_authority_and_signed_host(s3_server, monkeypatch, style, authority, path):
    url, requests, _ = s3_server
    monkeypatch.setenv('HTTPS_PROXY', 'http://127.0.0.1:1')
    record_dns(monkeypatch, {host: repeat('127.0.0.1') for host in ('localhost', 'test-bucket.localhost')})
    with s3_connector.s3_client({'endpoint_url': url}, 1, max_attempts=0, addressing_style=style) as client:
        client.head_object(Bucket='test-bucket', Key='key')

    sent_path, host, authorization = requests[0]
    assert sent_path == path
    assert host == f'{authority}:{url.rsplit(":", 1)[1]}'
    assert 'SignedHeaders=host;' in authorization


def test_s3_checks_tls_hostname(s3_server, monkeypatch):
    url, requests, _ = s3_server
    url = url.replace('localhost', 'wrong.example')
    record_dns(monkeypatch, {'wrong.example': repeat('127.0.0.1')})
    with s3_connector.s3_client({'endpoint_url': url}, 1, max_attempts=0) as client:
        with pytest.raises(SSLError):
            client.head_object(Bucket='test-bucket', Key='key')
    assert requests == []


def test_s3_revalidates_dns_on_retry(s3_server, monkeypatch):
    url, requests, set_statuses = s3_server
    set_statuses([500])
    queries = record_dns(monkeypatch, {'localhost': iter(['127.0.0.1', '127.0.0.1', '127.0.0.2'])})
    with s3_connector.s3_client({'endpoint_url': url}, 1, max_attempts=1) as client:
        with pytest.raises(HTTPClientError, match='Use a public endpoint'):
            client.head_object(Bucket='test-bucket', Key='key')
    assert queries == ['localhost'] * 3
    assert len(requests) == 1


def test_s3_does_not_follow_arbitrary_location(s3_server, monkeypatch):
    url, requests, set_statuses = s3_server
    set_statuses([302, 302])
    queries = record_dns(monkeypatch, {
        'localhost': repeat('127.0.0.1'), 'redirect.example': repeat('127.0.0.2'),
    })
    with s3_connector.s3_client({'endpoint_url': url}, 1, max_attempts=0) as client:
        with pytest.raises(ClientError):
            client.head_object(Bucket='test-bucket', Key='key')
    assert 'redirect.example' not in queries
    assert requests


def test_s3_denies_changed_authority_after_redirect(s3_server, monkeypatch):
    url, requests, set_statuses = s3_server
    set_statuses([302])
    queries = record_dns(monkeypatch, {
        'localhost': repeat('127.0.0.1'), 'redirect.example': repeat('127.0.0.2'),
    })
    with s3_connector.s3_client({'endpoint_url': url}, 1, max_attempts=1) as client:
        # Simulate endpoint rules selecting another authority on the retry.
        sends = iter([url, url.replace('localhost', 'redirect.example')])

        def change_destination(request, **kwargs):
            request.url = request.url.replace(url, next(sends))

        client.meta.events.register('before-send.s3.HeadObject', change_destination)
        client.meta.events.register_first('needs-retry.s3.HeadObject',
                                          lambda attempts, **kwargs: 0 if attempts == 1 else None)
        with pytest.raises(HTTPClientError, match='Use a public endpoint'):
            client.head_object(Bucket='test-bucket', Key='key')
    assert queries[-1] == 'redirect.example'
    assert [path for path, _, _ in requests].count('/test-bucket/key') == 1
    assert all(host == url.removeprefix('https://') for _, host, _ in requests)


def test_probe_and_stream_use_pinned_s3_transport(s3_server, monkeypatch):
    url, requests, _ = s3_server
    queries = record_dns(monkeypatch, {'localhost': repeat('127.0.0.1')})
    entry = {'kind': 's3', 'endpoint_url': url, 'bucket': 'test-bucket'}
    assert probe(entry, 1) == 'bucket / prefix listing'
    with s3_connector.s3_client(entry, 1, max_attempts=0) as client:
        body = client.get_object(Bucket='test-bucket', Key='key')['Body']
        try:
            assert body.read(3) == b'abc'
            assert body.read(3) == b'def'
            assert body.read(3) == b''
        finally:
            body.close()
    assert queries == ['localhost'] * 4
    assert 'list-type=2' in requests[0][0]
    assert requests[1][0] == '/test-bucket/key'
