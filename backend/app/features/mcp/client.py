"""Deployment-configured MCP client for the agent's external read-only tools."""

import asyncio
import json
import os
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator

from ...cluster.context import enabled as cluster_enabled, identity


_VERSION = '2025-11-25'
_VERSIONS = {'2025-03-26', '2025-06-18', _VERSION}
_CONFIG = 'PRISM_EXTERNAL_MCP_SERVERS'
_MAX_CONFIG = 32 * 1024
_MAX_REQUEST = 32 * 1024
_MAX_RESPONSE = 1024 * 1024
_MAX_RESULT = 60_000
_MAX_PAGES = 4
_DEADLINE = 10
_ServerID = Annotated[str, Field(pattern=r'^[a-z][a-z0-9_-]{0,47}$')]
_ToolName = Annotated[str, Field(pattern=r'^[a-zA-Z0-9_.-]{1,128}$')]
_WorkspaceID = Annotated[str, Field(min_length=1, max_length=200)]
_EnvName = Annotated[str, Field(pattern=r'^[A-Z_][A-Z0-9_]{0,127}$')]


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Discover(_Strict):
    server: _ServerID | None = Field(default=None, description='A configured server ID. Omit to list servers.')


class Call(_Strict):
    server: _ServerID
    tool: _ToolName
    arguments: dict = Field(default_factory=dict, description='Inputs for the named external tool.')


class _Server(_Strict):
    url: Annotated[str, Field(min_length=1, max_length=2048)]
    tools: list[_ToolName] = Field(min_length=1, max_length=24)
    token_env: _EnvName | None = None
    workspaces: list[_WorkspaceID] = Field(default_factory=list, max_length=128)

    @field_validator('url')
    @classmethod
    def fixed_endpoint(cls, url):
        if not url.isascii() or any(ord(char) <= 32 or ord(char) == 127 for char in url) or any(char in url for char in '\\#'):
            raise ValueError('Invalid MCP endpoint')
        parts = urlsplit(url)
        if not parts.hostname or parts.username is not None or parts.password is not None or parts.port == 0:
            raise ValueError('Invalid MCP endpoint')
        if parts.scheme == 'https' or (parts.scheme == 'http' and parts.hostname in {'localhost', '127.0.0.1', '::1'}):
            return url
        raise ValueError('Use HTTPS or a local loopback URL')


_SERVERS = TypeAdapter(Annotated[dict[_ServerID, _Server], Field(max_length=12)])


def _servers():
    raw = os.environ.get(_CONFIG, '')
    if not raw or len(raw) > _MAX_CONFIG:
        return {}
    try:
        entries = _SERVERS.validate_json(raw)
    except ValidationError:
        return {}
    if cluster_enabled():
        workspace = identity().workspace
        return {name: entry for name, entry in entries.items()
                if workspace != 'local' and workspace in entry.workspaces and urlsplit(entry.url).scheme == 'https'}
    return entries


def enabled():
    return bool(_servers())


def _lookup(server):
    entry = _servers().get(server)
    if entry is None:
        raise HTTPException(404, 'External MCP server is unavailable.')
    return entry


def _token(entry):
    if entry.token_env is None:
        return None
    token = os.environ.get(entry.token_env, '')
    if not token or len(token) > 8192 or any(not 33 <= ord(char) <= 126 for char in token):
        raise HTTPException(503, 'External MCP server credentials are unavailable.')
    return token


def _json(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':'))


def _invalid_constant(_):
    raise ValueError('Invalid JSON constant')


class _Remote:
    def __init__(self, client, endpoint, token):
        self.client = client
        self.endpoint = endpoint
        self.request_id = 0
        self.headers = {'Accept': 'application/json, text/event-stream', 'Accept-Encoding': 'identity',
                        'Content-Type': 'application/json'}
        if token:
            self.headers['Authorization'] = f'Bearer {token}'

    async def post(self, method, params, *, notification=False):
        self.request_id += 1
        message = {'jsonrpc': '2.0', 'method': method, 'params': params}
        if not notification:
            message['id'] = self.request_id
        body = _json(message).encode('ascii')
        if len(body) > _MAX_REQUEST:
            raise HTTPException(422, 'External MCP arguments exceed the size limit.')
        async with self.client.stream('POST', self.endpoint, content=body, headers=self.headers) as response:
            if notification and response.status_code == 202:
                return None
            if response.status_code != 200:
                raise ValueError('Unexpected MCP status')
            media_type = response.headers.get('content-type', '').partition(';')[0].strip().lower()
            if notification or media_type != 'application/json':
                raise ValueError('Unexpected MCP response type')
            if response.headers.get('content-encoding', 'identity').lower() != 'identity':
                raise ValueError('Unexpected MCP response encoding')
            data = bytearray()
            async for chunk in response.aiter_raw():
                if len(data) + len(chunk) > _MAX_RESPONSE:
                    raise ValueError('MCP response exceeds the size limit')
                data.extend(chunk)
            result = json.loads(data.decode('utf-8'), parse_constant=_invalid_constant)
            if (not isinstance(result, dict) or result.get('jsonrpc') != '2.0' or 'error' in result
                    or type(result.get('id')) is not int or result['id'] != self.request_id
                    or not isinstance(result.get('result'), dict)):
                raise ValueError('Invalid MCP response')
            return result['result'], response.headers

    async def initialize(self):
        result, headers = await self.post('initialize', {
            'protocolVersion': _VERSION, 'capabilities': {}, 'clientInfo': {'name': 'Prism', 'version': '1'},
        })
        version = result.get('protocolVersion')
        capabilities = result.get('capabilities')
        if (not isinstance(version, str) or version not in _VERSIONS or not isinstance(capabilities, dict)
                or not isinstance(capabilities.get('tools'), dict)):
            raise ValueError('Unsupported MCP server')
        self.headers['MCP-Protocol-Version'] = version
        session = headers.get('mcp-session-id')
        if session is not None:
            if not session or len(session) > 1024 or any(not 33 <= ord(char) <= 126 for char in session):
                raise ValueError('Invalid MCP session')
            self.headers['Mcp-Session-Id'] = session
        await self.post('notifications/initialized', {}, notification=True)

    async def tools(self, allowed):
        tools = {}
        advertised = set()
        cursors = set()
        params = {}
        for _ in range(_MAX_PAGES):
            result, _ = await self.post('tools/list', params)
            if not isinstance(result.get('tools'), list):
                raise ValueError('Invalid MCP tool list')
            for tool in result['tools']:
                if not isinstance(tool, dict) or not isinstance(tool.get('name'), str):
                    raise ValueError('Invalid MCP tool')
                name = tool['name']
                if name not in allowed:
                    continue
                if name in advertised:
                    raise ValueError('Duplicate MCP tool')
                advertised.add(name)
                annotations = tool.get('annotations', {})
                if not isinstance(annotations, dict):
                    raise ValueError('Invalid MCP annotations')
                if annotations.get('readOnlyHint') is not True or annotations.get('destructiveHint') is True:
                    continue
                schema = tool.get('inputSchema')
                description = tool.get('description', '')
                if not isinstance(schema, dict) or schema.get('type') != 'object' or not isinstance(description, str):
                    raise ValueError('Invalid MCP input schema')
                tools[name] = {'name': name, 'description': description[:1000], 'inputSchema': schema}
            cursor = result.get('nextCursor')
            if cursor is None:
                return tools
            if not isinstance(cursor, str) or not cursor or len(cursor) > 1024 or cursor in cursors:
                raise ValueError('Invalid MCP cursor')
            cursors.add(cursor)
            params = {'cursor': cursor}
        raise ValueError('MCP discovery exceeds the page limit')

    async def close_session(self):
        if 'Mcp-Session-Id' in self.headers:
            try:
                async with asyncio.timeout(0.5):
                    async with self.client.stream('DELETE', self.endpoint, headers=self.headers):
                        pass
            except (TimeoutError, httpx.HTTPError):
                pass


def _tool_content(result):
    if result.get('isError', False) is not False:
        raise HTTPException(502, 'External MCP tool could not complete the request.')
    if isinstance(result.get('structuredContent'), dict):
        return {'structuredContent': result['structuredContent']}
    content = result.get('content')
    if not isinstance(content, list):
        raise ValueError('Invalid MCP tool result')
    text = [block['text'] for block in content if isinstance(block, dict)
            and block.get('type') == 'text' and isinstance(block.get('text'), str)]
    if not text and content:
        raise ValueError('Unsupported MCP tool result')
    return {'content': [{'type': 'text', 'text': item} for item in text]}


async def _execute(server, entry, token, call_args):
    async with asyncio.timeout(_DEADLINE) as deadline:
        async with httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=4) as client:
            remote = _Remote(client, entry.url, token)
            try:
                await remote.initialize()
                tools = await remote.tools(set(entry.tools))
                if call_args is None:
                    return {'server': server, 'tools': list(tools.values())}
                if call_args.tool not in tools:
                    raise HTTPException(403, 'External MCP tool is unavailable.')
                result, _ = await remote.post('tools/call', {'name': call_args.tool, 'arguments': call_args.arguments})
                return {'server': server, 'tool': call_args.tool, **_tool_content(result)}
            finally:
                # This operation owns the negotiated session and never reuses it.
                if not deadline.expired():
                    await remote.close_session()


def _exchange(server, entry, call_args=None):
    token = _token(entry)
    # Closing this private loop does not wait for a timed-out system DNS lookup.
    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(_execute(server, entry, token, call_args))
        encoded = _json(result)
        if len(encoded) > _MAX_RESULT:
            raise HTTPException(502, 'External MCP output exceeds the size limit. Request a smaller result.')
        if token and _json(token)[1:-1] in encoded:
            raise ValueError('External MCP output contains credentials')
        return result
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, 'External MCP server timed out.') from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, RecursionError):
        raise HTTPException(502, 'External MCP server returned an invalid response or could not be reached.') from None
    finally:
        loop.close()


def discover(args):
    if args.server is None:
        return {'servers': sorted(_servers())}
    return _exchange(args.server, _lookup(args.server))


def call(args):
    entry = _lookup(args.server)
    if args.tool not in entry.tools:
        raise HTTPException(403, 'External MCP tool is unavailable.')
    try:
        if len(_json(args.arguments)) > _MAX_REQUEST - 512:
            raise ValueError('Too many arguments')
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, 'External MCP arguments are invalid or exceed the size limit.') from None
    return _exchange(args.server, entry, args)
