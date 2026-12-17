"""Real loopback TLS and SFTP transports for opt-in integration tests."""
import ipaddress,ssl,socketserver,threading
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

def certificate(root, *, dns_names=('localhost',), ip_addresses=('127.0.0.1',)):
    root=Path(root);key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')])
    names = [x509.DNSName(name) for name in dns_names]
    names.extend(x509.IPAddress(ipaddress.ip_address(address)) for address in ip_addresses)
    cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(datetime.now(timezone.utc)-timedelta(minutes=1)).not_valid_after(datetime.now(timezone.utc)+timedelta(days=1)).add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True).add_extension(x509.SubjectAlternativeName(names),critical=False).sign(key,hashes.SHA256())
    key_path=root/'key.pem';key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));key_path.chmod(0o600)
    cert_path=root/'cert.pem';cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert_path,key_path)
    return ctx,cert_path

@contextmanager
def smtp_tls(root):
    context,cert=certificate(root);messages=[]
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.wfile.write(b'220 prism-qa ESMTP\r\n');secure=False
            while True:
                line=self.rfile.readline()
                if not line:return
                verb=line.split(b' ',1)[0].strip().upper()
                if verb in {b'EHLO',b'HELO'}:self.wfile.write(b'250-prism-qa\r\n250-SIZE 20000000\r\n250 STARTTLS\r\n' if not secure else b'250 prism-qa\r\n')
                elif verb==b'STARTTLS':
                    self.wfile.write(b'220 Ready\r\n');self.wfile.flush()
                    self.connection=context.wrap_socket(self.connection,server_side=True)
                    self.rfile=self.connection.makefile('rb');self.wfile=self.connection.makefile('wb',buffering=0);secure=True
                elif verb==b'DATA':
                    if not secure:self.wfile.write(b'530 TLS required\r\n');continue
                    self.wfile.write(b'354 End with dot\r\n');data=[]
                    while True:
                        item=self.rfile.readline()
                        if item in {b'.\r\n',b''}:break
                        data.append(item[1:] if item.startswith(b'..') else item)
                    messages.append(b''.join(data));self.wfile.write(b'250 Accepted\r\n')
                elif verb==b'QUIT':self.wfile.write(b'221 Bye\r\n');return
                else:self.wfile.write(b'250 OK\r\n')
    class Server(socketserver.ThreadingTCPServer):daemon_threads=True;allow_reuse_address=True
    server=Server(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield server.server_address[1],messages,cert
    finally:server.shutdown();server.server_close();thread.join(timeout=2)

@contextmanager
def https_server(root,handler, *, dns_names=('localhost',), ip_addresses=('127.0.0.1',)):
    from http.server import ThreadingHTTPServer
    context,cert=certificate(root, dns_names=dns_names, ip_addresses=ip_addresses)
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    server.socket=context.wrap_socket(server.socket,server_side=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield f'https://127.0.0.1:{server.server_address[1]}',cert
    finally:server.shutdown();server.server_close();thread.join(timeout=2)

@contextmanager
def sftp_server(root):
    import os,posixpath,hmac,time,paramiko
    from .local_services import password
    root=Path(root);key=paramiko.RSAKey.generate(2048);secret=password();transports=[]
    class Authentication(paramiko.ServerInterface):
        def get_allowed_auths(self,username):return 'password'
        def check_auth_password(self,username,value):return paramiko.AUTH_SUCCESSFUL if username=='reader' and hmac.compare_digest(value,secret) else paramiko.AUTH_FAILED
        def check_channel_request(self,kind,channel):return paramiko.OPEN_SUCCEEDED if kind=='session' else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
    class Files(paramiko.SFTPServerInterface):
        def local(self,path):
            target=(root/path.lstrip('/')).resolve()
            if not target.is_relative_to(root.resolve()):raise OSError('Outside QA root')
            return target
        def canonicalize(self,path):return posixpath.normpath('/'+path.lstrip('/'))
        def stat(self,path):
            try:return paramiko.SFTPAttributes.from_stat(self.local(path).stat())
            except OSError:return paramiko.SFTP_NO_SUCH_FILE
        lstat=stat
        def open(self,path,flags,attr):
            try:
                handle=paramiko.SFTPHandle(flags);handle.readfile=self.local(path).open('rb');return handle
            except OSError:return paramiko.SFTP_NO_SUCH_FILE
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            transport=paramiko.Transport(self.request);transports.append(transport);transport.add_server_key(key);transport.set_subsystem_handler('sftp',paramiko.SFTPServer,Files)
            try:
                transport.start_server(server=Authentication())
                while transport.is_active():time.sleep(.02)
            finally:transport.close()
    class Server(socketserver.ThreadingTCPServer):daemon_threads=True;allow_reuse_address=True
    server=Server(('127.0.0.1',0),Handler);port=server.server_address[1]
    known=root/'known_hosts';known.write_text(f'[127.0.0.1]:{port} {key.get_name()} {key.get_base64()}\n')
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield port,secret,known
    finally:
        for transport in transports:transport.close()
        server.shutdown();server.server_close();thread.join(timeout=2)
