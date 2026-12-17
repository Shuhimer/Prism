"""Deployment configuration for the protected connector HTTP transport."""

import base64
import ipaddress
import json
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from fastapi import HTTPException


def proxy_error():
    return HTTPException(
        503, 'The connector proxy configuration is invalid.',
        headers={'X-Prism-Error-Code': 'connector_proxy_invalid'},
    )


@dataclass(frozen=True)
class ConnectorProxy:
    host: str
    port: int
    bypass: tuple
    authorization: str | None = field(repr=False)

    def bypasses(self, host, addresses):
        host = host.rstrip('.').lower()
        for entry in self.bypass:
            if isinstance(entry, str):
                if host == entry or (entry.startswith('.') and (
                    host == entry[1:] or host.endswith(entry)
                )):
                    return True
            elif all(ipaddress.ip_address(ip.split('%', 1)[0]) in entry for ip in addresses):
                return True
        return False


def _bypass_rules(raw):
    for value in raw.split(','):
        value = value.strip().lower().rstrip('.')
        if not value:
            continue
        try:
            yield ipaddress.ip_network(value, strict=False)
        except ValueError:
            labels = value.removeprefix('.').split('.')
            if not all(label and label.replace('-', '').isascii()
                       and label.replace('-', '').isalnum() for label in labels):
                raise
            yield value


def _authorization(secret_env):
    if not secret_env:
        return None
    secret = json.loads(os.environ[secret_env])
    if not isinstance(secret, dict):
        raise ValueError()
    username, password = secret.get('username'), secret.get('password')
    if not isinstance(username, str) or not username or ':' in username or not isinstance(password, str):
        raise ValueError()
    value = base64.b64encode(f'{username}:{password}'.encode()).decode('ascii')
    return f'Basic {value}'


def connector_proxy():
    url = os.environ.get('PRISM_CONNECTOR_PROXY_URL', '')
    secret_env = os.environ.get('PRISM_CONNECTOR_PROXY_SECRET_ENV', '')
    bypass = os.environ.get('PRISM_CONNECTOR_PROXY_BYPASS', '')
    if not url:
        if secret_env or bypass:
            raise proxy_error()
        return None
    try:
        parts = urlsplit(url)
        if (parts.scheme != 'https' or not parts.hostname or parts.port == 0 or parts.netloc.endswith(':')
                or '@' in parts.netloc or parts.path not in ('', '/') or '?' in url or '#' in url
                or any(character.isspace() or ord(character) < 32 for character in url)):
            raise ValueError()
        return ConnectorProxy(parts.hostname, parts.port or 443, tuple(_bypass_rules(bypass)), _authorization(secret_env))
    except (KeyError, ValueError):
        raise proxy_error() from None
