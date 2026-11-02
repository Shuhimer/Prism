"""Exercise the public APIs and worker queue against a real local HTTP provider."""
import ipaddress
import json
import ssl
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pandas as pd
import pytest
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient

from app import storage
from app.main import app


@pytest.fixture
def local_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY', Fernet.generate_key().decode())
    monkeypatch.setenv('PRISM_AI_ALLOWED_HOSTS', '127.0.0.1')
    monkeypatch.setenv('NO_PROXY', '127.0.0.1,localhost,testserver')
    for name in ('PRISM_AI_API_KEY', 'PRISM_AI_BASE_URL', 'PRISM_AI_MODEL'):
        monkeypatch.delenv(name, raising=False)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def fake_provider(tmp_path, monkeypatch):
    servers = []

    def start(tls=False):
        state = SimpleNamespace(replies=deque(), requests=[])

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                state.requests.append({'path': self.path, 'authorization': self.headers.get('Authorization'), 'payload': payload})
                status, body = state.replies.popleft() if state.replies else (500, {'error': 'Unexpected provider request'})
                encoded = json.dumps(body).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        if tls:
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
            cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
                    .serial_number(x509.random_serial_number()).not_valid_before(datetime.now(timezone.utc) - timedelta(minutes=1))
                    .not_valid_after(datetime.now(timezone.utc) + timedelta(days=1))
                    .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
                    .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True).sign(key, hashes.SHA256()))
            cert_path, key_path = tmp_path / 'provider.pem', tmp_path / 'provider.key'
            cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert_path, key_path)
            server.socket = context.wrap_socket(server.socket, server_side=True)
            monkeypatch.setenv('REQUESTS_CA_BUNDLE', str(cert_path))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append((server, thread))
        state.url = f'{"https" if tls else "http"}://127.0.0.1:{server.server_port}/v1'
        return state

    yield start
    for server, thread in servers:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def completion(content=None, calls=None):
    message = {'role': 'assistant', 'content': content}
    if calls:
        message['tool_calls'] = [{'id': identifier, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(arguments)}} for identifier, name, arguments in calls]
    return 200, {'choices': [{'message': message}]}


def wait_job(client, identifier):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        response = client.get('/api/jobs/' + identifier)
        assert response.status_code == 200, response.text
        job = response.json()
        if job['status'] in {'succeeded', 'failed'}:
            assert job['status'] == 'succeeded', job
            return job
        time.sleep(.01)
    pytest.fail('Local agent job did not finish')


def test_http_chat_metadata_proposals_and_filtered_analysis(local_client, fake_provider, monkeypatch):
    provider = fake_provider()
    monkeypatch.setenv('PRISM_AI_BASE_URL', provider.url)
    monkeypatch.setenv('PRISM_AI_API_KEY', 'local-test-provider-key')
    monkeypatch.setenv('PRISM_AI_MODEL', 'local-text-model')
    source = storage.save('HTTP integration', pd.DataFrame({'x': [1., 3., None, 100.], 'group': ['a', 'a', 'a', 'b'], 'private': ['never send raw rows'] * 4}))
    identifier = source['id']
    filters = [{'column': 'group', 'operator': 'in', 'values': ['a']}]
    chart = {'kind': 'bar', 'x': 'group', 'y': 'x', 'aggregation': 'mean'}
    common = {'title': 'Requested view', 'reason': 'Requested change', 'dataset_id': identifier}
    provider.replies.extend([
        completion(calls=[('metadata', 'dataset_metadata', {'dataset_id': identifier, 'columns': ['x'], 'filters': filters})]),
        completion(calls=[
            ('chart', 'propose_visualization', {**common, 'type': 'chart', 'charts': [chart]}),
            ('update', 'propose_visualization', {**common, 'type': 'update_chart', 'charts': [chart], 'board_id': 'board-http', 'widget_id': 'chart-http', 'revision': 3}),
            ('filters', 'set_filters', {**common, 'type': 'set_filters', 'charts': [], 'filters': filters, 'board_id': 'board-http', 'revision': 3}),
            ('analysis', 'run_analysis', {'dataset_id': identifier, 'config': {'method': 'descriptive', 'features': ['x']}, 'filters': filters}),
        ]),
        completion('Ready'),
    ])
    response = local_client.post('/api/agent/chat', json={'message': 'Summarize selected observations and prepare the requested views.', 'context': {
        'page': 'dashboard', 'dataset_id': identifier, 'board_id': 'board-http', 'widget_id': 'chart-http', 'filters': filters,
        'board': {'id': 'board-http', 'name': 'HTTP board', 'revision': 3, 'widgets': [{'id': 'chart-http', 'datasetId': identifier, 'config': chart}]},
    }})
    assert response.status_code == 202, response.text
    reply = wait_job(local_client, response.json()['id'])['result']['value']
    assert reply['model'] == 'local-text-model'
    assert [proposal['type'] for proposal in reply['proposals']] == ['chart', 'update_chart', 'set_filters']
    assert reply['proposals'][1]['widget_id'] == 'chart-http'
    assert reply['proposals'][1]['revision'] == 3
    assert reply['proposals'][2]['filters'][0]['values'] == ['a']
    assert len(reply['analysis_jobs']) == 1
    analysis = wait_job(local_client, reply['analysis_jobs'][0]['id'])['result']['analysis']
    assert analysis['dataset_id'] == identifier
    assert analysis['source_rows'] == analysis['population_rows'] == 3
    stats = analysis['tables'][0]['rows'][0]
    assert (stats['mean'], stats['50%'], stats['count'], stats['missing']) == (2, 2, 2, 1)
    assert len(provider.requests) == 3
    assert all(request['path'] == '/v1/chat/completions' and request['authorization'] == 'Bearer local-test-provider-key' for request in provider.requests)
    tools = {tool['function']['name'] for tool in provider.requests[0]['payload']['tools']}
    assert {'dataset_metadata', 'propose_visualization', 'set_filters', 'run_analysis'} <= tools
    final_messages = provider.requests[-1]['payload']['messages']
    metadata = next(json.loads(message['content']) for message in final_messages if message.get('tool_call_id') == 'metadata')
    assert metadata['rows'] == 3
    assert metadata['columns'][0]['mean'] == 2
    assert metadata['columns'][0]['missing'] == 1
    assert 'never send raw rows' not in json.dumps(provider.requests)
    assert 'local-test-provider-key' not in response.text + json.dumps(reply)


def test_registry_probe_and_text_image_requests_over_real_https(local_client, fake_provider):
    provider = fake_provider(tls=True)
    provider.replies.extend([
        (400, {'error': {'message': 'This model does not support image input; only text'}}),
        completion('red'),
        completion('Text complete'),
        completion('Image complete'),
    ])
    models = []
    for name in ('text-model', 'vision-model'):
        response = local_client.post('/api/ai-models', json={'name': name, 'model': name, 'base_url': provider.url, 'api_key': 'registry-local-key'})
        assert response.status_code == 201, response.text
        models.append(response.json())
    assert [model['vision_status'] for model in models] == ['unsupported', 'supported']
    image = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aXioAAAAASUVORK5CYII='
    for model, images in zip(models, [[], [image]]):
        response = local_client.post('/api/agent/chat', json={'model_id': model['id'], 'message': 'Describe the input', 'images': images, 'context': {'page': 'datasets'}})
        assert response.status_code == 202, response.text
        reply = wait_job(local_client, response.json()['id'])['result']['value']
        assert reply['model_id'] == model['id']
        assert reply['model'] == model['model']
    assert len(provider.requests) == 4
    text, vision = [request['payload'] for request in provider.requests[2:]]
    assert text['model'] == 'text-model'
    assert isinstance(text['messages'][-1]['content'], str)
    assert vision['model'] == 'vision-model'
    assert vision['messages'][-1]['content'][1] == {'type': 'image_url', 'image_url': {'url': image}}
    assert all(request['authorization'] == 'Bearer registry-local-key' for request in provider.requests)
    public = local_client.get('/api/ai-models')
    assert public.status_code == 200
    assert 'registry-local-key' not in public.text
