"""The MCP client reaches only administrator-configured endpoints and tools."""

import asyncio
import json

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app import storage
from app.cluster.context import scope
from app.features.mcp import client
from app.main import app

URL = 'https://remote.test/api/mcp?__workspace=remote-workspace'
TOKEN = 'outbound-test-token-' + 'x' * 32


@pytest.fixture
def configure(monkeypatch):
    def setup(**overrides):
        settings = {'url': URL, 'tools': ['list_datasets'], 'token_env': 'REMOTE_MCP_TOKEN', **overrides}
        monkeypatch.setenv('PRISM_EXTERNAL_MCP_SERVERS', json.dumps({'reports': settings}))
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('REMOTE_MCP_TOKEN', TOKEN)
    setup()
    return setup


def use_transport(monkeypatch, transport):
    async_client = httpx.AsyncClient

    def create(**kwargs):
        assert kwargs['trust_env'] is False
        assert kwargs['follow_redirects'] is False
        return async_client(transport=transport, **kwargs)

    monkeypatch.setattr(client.httpx, 'AsyncClient', create)


class Body(httpx.AsyncByteStream):
    def __init__(self, *chunks):
        self.chunks = chunks

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk


def rpc(message, result, headers=None):
    data = json.dumps({'jsonrpc': '2.0', 'id': message['id'], 'result': result}).encode()
    return httpx.Response(200, headers={'Content-Type': 'application/json', **(headers or {})}, stream=Body(data))


def initialize(message, headers=None):
    return rpc(message, {'protocolVersion': '2025-06-18', 'capabilities': {'tools': {}}}, headers)


def tool(name='list_datasets', **annotations):
    return {'name': name, 'inputSchema': {'type': 'object'}, 'annotations': {'readOnlyHint': True, **annotations}}


def test_prism_roundtrip(configure, monkeypatch, tmp_path):
    configure(url='https://remote.test/api/mcp')
    monkeypatch.setenv('PRISM_MCP_ENABLED', '1')
    monkeypatch.setenv('PRISM_MCP_TOKEN', TOKEN)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    use_transport(monkeypatch, httpx.ASGITransport(app=app))

    assert client.enabled()
    assert client.discover(client.Discover()) == {'servers': ['reports']}
    discovered = client.discover(client.Discover(server='reports'))
    assert [value['name'] for value in discovered['tools']] == ['list_datasets']
    assert discovered['tools'][0]['inputSchema']['type'] == 'object'
    result = client.call(client.Call(server='reports', tool='list_datasets'))
    assert result['tool'] == 'list_datasets'
    assert isinstance(result['structuredContent'], dict)


def test_cluster_uses_explicit_workspace_scope(configure, monkeypatch):
    configure(workspaces=['approved'])
    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    assert not client.enabled()
    with scope('member', 'unapproved'):
        assert client.discover(client.Discover()) == {'servers': []}
        with pytest.raises(HTTPException) as rejected:
            client.call(client.Call(server='reports', tool='list_datasets'))
        assert rejected.value.status_code == 404
    with scope('member', 'approved'):
        assert client.enabled()
        assert client.discover(client.Discover()) == {'servers': ['reports']}
        configure(workspaces=['approved'], url='http://127.0.0.1:8000/api/mcp')
        assert not client.enabled()


def test_unknown_tool_and_endpoint_rejected_before_network(configure):
    with pytest.raises(ValidationError):
        client.Call(server=URL, tool='list_datasets')
    with pytest.raises(ValidationError):
        client.Discover(url=URL)
    with pytest.raises(HTTPException) as rejected:
        client.call(client.Call(server='reports', tool='run_analysis'))
    assert rejected.value.status_code == 403
    configure(url='https://user:secret@remote.test/api/mcp')
    assert not client.enabled()


def test_session_and_paginated_discovery_exclude_writes(configure, monkeypatch):
    configure(tools=['list_datasets', 'run_analysis', 'unknown_policy'])
    methods = []

    def handle(request):
        assert str(request.url) == URL
        assert request.headers['Authorization'] == f'Bearer {TOKEN}'
        if request.method == 'DELETE':
            assert request.headers['Mcp-Session-Id'] == 'test-session'
            return httpx.Response(405)
        message = json.loads(request.content)
        method = message['method']
        methods.append(method)
        if method == 'initialize':
            return initialize(message, {'Mcp-Session-Id': 'test-session'})
        assert request.headers['Mcp-Session-Id'] == 'test-session'
        assert request.headers['MCP-Protocol-Version'] == '2025-06-18'
        if method == 'notifications/initialized':
            assert 'id' not in message
            return httpx.Response(202)
        assert method == 'tools/list'
        if not message['params']:
            return rpc(message, {'tools': [tool()], 'nextCursor': 'next'})
        assert message['params'] == {'cursor': 'next'}
        unannotated = {'name': 'unknown_policy', 'inputSchema': {'type': 'object'}}
        return rpc(message, {'tools': [tool('run_analysis', readOnlyHint=False), unannotated, tool('unlisted')]})

    use_transport(monkeypatch, httpx.MockTransport(handle))
    result = client.discover(client.Discover(server='reports'))
    assert [value['name'] for value in result['tools']] == ['list_datasets']
    with pytest.raises(HTTPException) as rejected:
        client.call(client.Call(server='reports', tool='run_analysis'))
    assert rejected.value.status_code == 403
    assert methods == ['initialize', 'notifications/initialized', 'tools/list', 'tools/list'] * 2


@pytest.mark.parametrize('failure', ['redirect', 'oversized', 'timeout', 'credential'])
def test_remote_failures_are_bounded_and_sanitized(configure, monkeypatch, failure):
    requests = []
    monkeypatch.setattr(client, '_DEADLINE', 0.05)

    async def handle(request):
        requests.append(str(request.url))
        message = json.loads(request.content)
        if failure == 'redirect':
            return httpx.Response(307, headers={'Location': 'https://unexpected.test'})
        if failure == 'timeout':
            await asyncio.sleep(10)
        if failure == 'oversized':
            return httpx.Response(200, headers={'Content-Type': 'application/json'},
                                  stream=Body(b'x' * client._MAX_RESPONSE, b'x'))
        if message['method'] == 'initialize':
            return initialize(message)
        if message['method'] == 'notifications/initialized':
            return httpx.Response(202)
        return rpc(message, {'tools': [{**tool(), 'description': TOKEN}]})

    use_transport(monkeypatch, httpx.MockTransport(handle))
    with pytest.raises(HTTPException) as rejected:
        client.discover(client.Discover(server='reports'))
    assert rejected.value.status_code == (504 if failure == 'timeout' else 502)
    assert TOKEN not in rejected.value.detail
    assert set(requests) == {URL}
