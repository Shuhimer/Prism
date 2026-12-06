"""Local OpenAI-compatible provider servers shared by agent HTTP and streaming tests."""
import ipaddress
import json
import ssl
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


@pytest.fixture
def provider_server():
    state={'events':[],'payload':None,'closed':threading.Event()}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            state['payload']=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
            try:
                for delay,data in state['events']:
                    time.sleep(delay);self.wfile.write(data);self.wfile.flush()
            except (BrokenPipeError,ConnectionResetError):pass
            finally:state['closed'].set()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    yield state,f'http://127.0.0.1:{server.server_port}/v1'
    server.shutdown();server.server_close();thread.join(timeout=2)


def event(delta,finish=None):
    return ('data: '+json.dumps({'choices':[{'index':0,'delta':delta,'finish_reason':finish}]})+'\n\n').encode()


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
                encoded = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'text/event-stream' if isinstance(body, bytes) else 'application/json')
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
