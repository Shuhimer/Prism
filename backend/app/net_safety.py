"""Outbound destination checks shared by connector HTTP paths.

Hostnames are resolved once, every address must be globally routable (unless the
host or address is allowed through PRISM_CONNECTOR_ALLOWED_HOSTS) and the TCP
connection is pinned to the validated address. TLS SNI, Host header and
certificate verification keep using the original hostname.
"""
import ipaddress
import os
import socket
from urllib.parse import urlsplit

import requests
import urllib3
from fastapi import HTTPException

GENERIC_MESSAGE = 'Use a public endpoint or ask an administrator to allow this host.'


def _blocked(status=422):
    return HTTPException(status, GENERIC_MESSAGE, headers={'X-Prism-Error-Code': 'connector_host_blocked'})


def _entries():
    raw = os.environ.get('PRISM_CONNECTOR_ALLOWED_HOSTS', '')
    hosts, networks = set(), []
    for item in raw.split(','):
        item = item.strip().lower()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            hosts.add(item.strip('[]'))
    return hosts, networks


def _normalize(address):
    ip = ipaddress.ip_address(address.split('%', 1)[0])
    return ip.ipv4_mapped if getattr(ip, 'ipv4_mapped', None) else ip


def _permitted(host, ip, hosts, networks):
    if host in hosts or str(ip) in hosts:
        return True
    return any(ip.version == net.version and ip in net for net in networks)


def resolve_public(host, port):
    """Return validated addresses for host or raise a generic HTTPException."""
    host = (host or '').strip().lower().strip('[]')
    if not host:
        raise _blocked()
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        addresses = list(dict.fromkeys(item[4][0] for item in infos))
        ips = [_normalize(a) for a in addresses]
    except (OSError, ValueError):
        raise HTTPException(422, 'The endpoint hostname could not be resolved.', headers={'X-Prism-Error-Code': 'connector_dns_failed'}) from None
    if not ips:
        raise HTTPException(422, 'The endpoint hostname could not be resolved.', headers={'X-Prism-Error-Code': 'connector_dns_failed'})
    hosts, networks = _entries()
    if any((not ip.is_global or ip.is_multicast) and not _permitted(host, ip, hosts, networks) for ip in ips):
        raise _blocked()
    return addresses


def validate_endpoint(url):
    """Validate an http(s) URL host and resolve it. Returns (host, port, addresses)."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port or (443 if parts.scheme == 'https' else 80)
        if parts.scheme not in {'http', 'https'} or not host or parts.username or parts.password:
            raise ValueError()
    except (ValueError, TypeError):
        raise _blocked() from None
    return host.lower(), port, resolve_public(host, port)


def validate_host_form(url):
    """Save-time check that needs no DNS: literal IPs and obvious local names."""
    try:
        host = (urlsplit(url).hostname or '').lower()
    except ValueError:
        raise _blocked() from None
    hosts, networks = _entries()
    try:
        ip = _normalize(host)
    except ValueError:
        if host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')):
            if host not in hosts:
                raise _blocked() from None
        return
    if (not ip.is_global or ip.is_multicast) and not _permitted(host, ip, hosts, networks):
        raise _blocked()


def _connect(conn):
    from urllib3.util.connection import create_connection
    addresses = resolve_public(conn.host, conn.port)
    return create_connection((addresses[0], conn.port), conn.timeout, source_address=conn.source_address, socket_options=conn.socket_options)


class _PinnedHTTPSConnection(urllib3.connection.HTTPSConnection):
    def _new_conn(self):
        return _connect(self)


class _PinnedHTTPConnection(urllib3.connection.HTTPConnection):
    def _new_conn(self):
        return _connect(self)


class _PinnedHTTPSPool(urllib3.connectionpool.HTTPSConnectionPool):
    ConnectionCls = _PinnedHTTPSConnection


class _PinnedHTTPPool(urllib3.connectionpool.HTTPConnectionPool):
    ConnectionCls = _PinnedHTTPConnection


class SafeAdapter(requests.adapters.HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = dict(self.poolmanager.pool_classes_by_scheme, https=_PinnedHTTPSPool, http=_PinnedHTTPPool)


def safe_session():
    session = requests.Session()
    session.trust_env = False  # no proxy env: the pinned connection must reach the validated IP directly
    session.mount('https://', SafeAdapter(max_retries=0))
    session.mount('http://', SafeAdapter(max_retries=0))
    return session


def safe_request(method, url, **kwargs):
    """requests.request replacement: validated, pinned, never follows redirects."""
    validate_endpoint(url)
    kwargs['allow_redirects'] = False
    session = safe_session()
    response = session.request(method, url, **kwargs)
    original_close = response.close
    def close():
        original_close()
        session.close()
    response.close = close
    return response


def check_s3_endpoint(entry):
    """Use-time check for an optional S3 endpoint_url (no-op when unset)."""
    endpoint = entry.get('endpoint_url')
    if endpoint:
        validate_endpoint(endpoint)
