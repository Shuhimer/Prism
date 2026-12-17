"""Outbound destination checks shared by connector HTTP paths.

Hostnames are resolved once, every address must be globally routable (unless the
host or address is allowed through PRISM_CONNECTOR_ALLOWED_HOSTS) and the TCP
connection is pinned to the validated address. TLS SNI, Host header and
certificate verification keep using the original hostname.
"""
import ipaddress
import os
import socket
import ssl
from urllib.parse import urlsplit

import requests
import urllib3
from fastapi import HTTPException
from urllib3.connection import ProxyConfig
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

from .connector_proxy import connector_proxy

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


def _dial(conn, address, port):
    from urllib3.util.connection import create_connection
    try:
        return create_connection(
            (address, port), conn.timeout, source_address=conn.source_address,
            socket_options=conn.socket_options,
        )
    except TimeoutError:
        raise ConnectTimeoutError(conn, 'The connector connection timed out.') from None
    except OSError:
        raise NewConnectionError(conn, 'The connector could not open a connection.') from None


def _destination(conn, *, https):
    addresses = resolve_public(conn._dns_host, conn.port)
    proxy = connector_proxy()
    if proxy and proxy.bypasses(conn.host, addresses):
        proxy = None
    if proxy and not https:
        raise HTTPException(422, 'The connector proxy requires an HTTPS destination.',
                            headers={'X-Prism-Error-Code': 'connector_proxy_https_required'})
    return addresses[0], proxy


class _PinnedHTTPS:
    def putrequest(self, method, url, skip_host=False, skip_accept_encoding=False):
        # http.client otherwise uses the CONNECT authority as the Host header.
        super().putrequest(method, url, skip_host=True, skip_accept_encoding=skip_accept_encoding)
        if not skip_host:
            host = self._dns_host
            if ':' in host and not host.startswith('['):
                host = f'[{host}]'
            authority = host if self.port == 443 else f'{host}:{self.port}'
            self.putheader('Host', authority)

    def _new_conn(self):
        address, proxy = _destination(self, https=True)
        if proxy is None:
            return _dial(self, address, self.port)

        # CONNECT receives only the validated IP. Keep TLS identity tied to the
        # origin and use the deployment trust store to verify the proxy itself.
        if '%' in address:
            raise HTTPException(422, 'The connector proxy cannot tunnel to a scoped address.')
        address = str(_normalize(address))
        authority = f'[{address}]:{self.port}' if ':' in address else f'{address}:{self.port}'
        headers = {'Host': authority}
        if proxy.authorization:
            headers['Proxy-Authorization'] = proxy.authorization
        self.server_hostname = self.host
        self.set_tunnel(address, self.port, headers=headers, scheme='https')
        self._connector_proxy_host = proxy.host
        self.proxy_config = ProxyConfig(
            ssl.create_default_context(), False, None, None,
        )
        return _dial(self, proxy.host, proxy.port)

    def _connect_tls_proxy(self, hostname, sock):
        return super()._connect_tls_proxy(self._connector_proxy_host, sock)

    def _tunnel(self):
        try:
            super()._tunnel()
        except TimeoutError:
            raise ConnectTimeoutError(self, 'The connector proxy tunnel timed out.') from None
        except (OSError, ValueError, urllib3.exceptions.HTTPError):
            # Proxy responses may echo credentials in an error reason.
            raise OSError('The connector proxy refused the HTTPS tunnel.') from None
        finally:
            self._tunnel_headers.clear()


class _PinnedHTTP:
    def _new_conn(self):
        address, _ = _destination(self, https=False)
        return _dial(self, address, self.port)


class _PinnedHTTPSConnection(_PinnedHTTPS, urllib3.connection.HTTPSConnection):
    pass


class _PinnedHTTPConnection(_PinnedHTTP, urllib3.connection.HTTPConnection):
    pass


class _FreshConnectionPool:
    # Revalidate the destination on every attempt, including retries.
    def _put_conn(self, conn):
        if conn is not None:
            conn.close()
        super()._put_conn(None)


class _PinnedHTTPSPool(_FreshConnectionPool, urllib3.connectionpool.HTTPSConnectionPool):
    ConnectionCls = _PinnedHTTPSConnection


class _PinnedHTTPPool(_FreshConnectionPool, urllib3.connectionpool.HTTPConnectionPool):
    ConnectionCls = _PinnedHTTPConnection


class SafeAdapter(requests.adapters.HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = dict(
            self.poolmanager.pool_classes_by_scheme, https=_PinnedHTTPSPool, http=_PinnedHTTPPool,
        )

    def proxy_manager_for(self, *args, **kwargs):
        # The deployment proxy is handled inside the pinned transport.
        raise HTTPException(422, 'Use the deployment connector proxy setting.')


def safe_session():
    session = requests.Session()
    session.trust_env = False
    session.mount('https://', SafeAdapter(max_retries=0))
    session.mount('http://', SafeAdapter(max_retries=0))
    return session


def safe_request(method, url, **kwargs):
    """requests.request replacement with destination validation and no redirects."""
    validate_endpoint(url)
    kwargs['allow_redirects'] = False
    session = safe_session()
    try:
        response = session.request(method, url, **kwargs)
    except BaseException:
        session.close()
        raise

    original_close = response.close

    def close():
        try:
            original_close()
        finally:
            session.close()

    response.close = close
    return response
