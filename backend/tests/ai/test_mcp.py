"""MCP is an opt-in, authenticated JSON-RPC surface of the real application."""
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import activity, storage
from app.features.mcp import quota, transport
from app.main import app

TOKEN = 'test-token-' + 'x' * 32
HEADERS = {'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/json, text/event-stream'}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('PRISM_MCP_ENABLED', '1')
    monkeypatch.setenv('PRISM_MCP_TOKEN', TOKEN)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    with TestClient(app) as client:
        yield client


def post(client, method, params=None, identifier=1, headers=None):
    body = {'jsonrpc': '2.0', 'method': method}
    if identifier is not None:
        body['id'] = identifier
    if params is not None:
        body['params'] = params
    return client.post('/api/mcp', json=body, headers=headers or HEADERS)


def rpc(response):
    assert response.status_code == 200, response.text
    if response.headers.get('content-type', '').startswith('text/event-stream'):
        return json.loads(next(line[5:].strip() for line in response.text.splitlines() if line.startswith('data:')))
    return response.json()


def initialize(client):
    response = post(client, 'initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}})
    assert rpc(response)['result']['protocolVersion'] == '2025-06-18'
    headers = dict(HEADERS)
    if response.headers.get('mcp-session-id'):
        headers['Mcp-Session-Id'] = response.headers['mcp-session-id']
    headers['MCP-Protocol-Version'] = '2025-06-18'
    assert post(client, 'notifications/initialized', identifier=None, headers=headers).status_code == 202
    return headers


def call(client, headers, name, arguments):
    result = rpc(post(client, 'tools/call', {'name': name, 'arguments': arguments}, headers=headers))
    return result


def payload(result):
    assert 'error' not in result, result
    value = result['result']
    assert not value.get('isError'), value
    if 'structuredContent' in value:
        return value['structuredContent']
    return json.loads(value['content'][0]['text'])


def test_local_auth_and_origin(client, monkeypatch):
    assert post(client, 'tools/list', headers={'Accept': HEADERS['Accept']}).status_code in (401, 403)
    assert post(client, 'tools/list', headers={**HEADERS, 'Authorization': 'Bearer wrong'}).status_code in (401, 403)
    assert post(client, 'tools/list', headers={**HEADERS, 'Origin': 'https://evil.example'}).status_code == 403
    monkeypatch.setenv('PRISM_MCP_TOKEN', 'short')
    assert post(client, 'tools/list').status_code in (401, 403, 503)


def test_tools_and_analysis(client, monkeypatch):
    monkeypatch.setenv('PRISM_MCP_ALLOW_ANALYSIS', '1')
    dataset = storage.save('MCP test dataset', pd.DataFrame({'x': [1., 2., 3., 4.]}))['id']
    headers = initialize(client)
    tools = rpc(post(client, 'tools/list', headers=headers))['result']['tools']
    names = {tool['name'] for tool in tools}
    assert {'list_datasets', 'dataset_overview', 'run_analysis', 'get_analysis_result'} <= names
    assert 'app_operation' not in names
    assert dataset in json.dumps(payload(call(client, headers, 'list_datasets', {})))
    assert dataset in json.dumps(payload(call(client, headers, 'dataset_overview', {'dataset_id': dataset})))
    denied = call(client, headers, 'app_operation', {})
    assert 'error' in denied or denied['result'].get('isError')
    submitted = payload(call(client, headers, 'run_analysis', {'dataset_id': dataset, 'config': {'method': 'descriptive', 'features': ['x']}}))
    job_id = submitted.get('job_id') or submitted.get('id')
    assert job_id, submitted
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = payload(call(client, headers, 'get_analysis_result', {'job_id': job_id}))
        if result.get('status') in ('succeeded', 'failed', 'completed'):
            assert result['status'] != 'failed', result
            break
        time.sleep(.05)
    else:
        pytest.fail(f'Analysis did not finish: {result}')


def test_analysis_requires_opt_in(client, monkeypatch):
    monkeypatch.delenv('PRISM_MCP_ALLOW_ANALYSIS', raising=False)
    headers = initialize(client)
    names = {tool['name'] for tool in rpc(post(client, 'tools/list', headers=headers))['result']['tools']}
    assert 'run_analysis' not in names
    denied = call(client, headers, 'run_analysis', {})
    assert denied['error']['code'] == -32602


def test_disabled_and_invalid_requests(client, monkeypatch):
    assert post(client, 'ping', headers={**HEADERS, 'MCP-Protocol-Version': 'unknown'}).status_code == 400
    assert client.post('/api/mcp', headers={**HEADERS, 'Content-Type': 'application/json'},
                       content=b'x' * (1024 * 1024 + 1)).status_code == 413
    monkeypatch.delenv('PRISM_MCP_ENABLED')
    monkeypatch.setattr(quota, 'reserve', lambda **_: pytest.fail('Disabled MCP accessed quota storage'))
    assert post(client, 'initialize').status_code == 404
    assert post(client, 'tools/list').status_code == 404


def test_external_tool_boundaries(client, monkeypatch):
    from app import activity
    events = []
    monkeypatch.setattr(activity, 'safe_record', lambda *args: events.append(args))
    headers = initialize(client)
    secret = 'private-invalid-column'
    failed = call(client, headers, 'read_chart_aggregates', {'draft': {'measure': secret}})
    assert failed['result']['isError'] and secret not in json.dumps(failed)
    dataset = storage.save('chart', pd.DataFrame({'region': ['A', 'B', 'A'], 'sales': [4, 2, 5]}))['id']
    draft = dict(dataset_id=dataset, group_by='region', measure='sales', aggregation='sum')
    chart = payload(call(client, headers, 'read_chart_aggregates', {'draft': draft, 'order': 'highest'}))
    assert chart['items'][0]['value'] == 9
    assert chart['items'][0]['label'] == 'A'
    assert [e[2] for e in events if e[0] == 'mcp'] == ['failed', 'success']
    assert dataset not in str(events) and secret not in str(events)
    assert 'open_app' not in payload(call(client, headers, 'analysis_guidance', {}))
    assert post(client, 'ping', headers={**HEADERS, 'Authorization': 'Bearer invalid'}).status_code == 401


def test_cluster_does_not_accept_local_token(client, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    monkeypatch.delenv('PRISM_JWT_ISSUER', raising=False)
    assert post(client, 'ping').status_code == 503
    assert post(client, 'ping', headers={'Accept': HEADERS['Accept']}).status_code == 401


def test_workspace_selection_does_not_reuse_another_catalog(client):
    headers = initialize(client)
    source = storage.save('private-dataset-name', pd.DataFrame({'x': [1, 2]}))['id']
    other = client.post('/api/workspaces', json={'name': 'Other workspace'}).json()['id']
    assert source in json.dumps(payload(call(client, headers, 'list_datasets', {})))
    response = client.post('/api/mcp', params={'__workspace': other}, headers=headers, json={
        'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
        'params': {'name': 'dataset_overview', 'arguments': {'dataset_id': source}},
    })
    assert rpc(response)['result']['isError']
    assert 'private-dataset-name' not in response.text


def test_mcp_quotas_apply_before_dispatch_and_reset(client, monkeypatch):
    monkeypatch.setenv('PRISM_MCP_ALLOW_ANALYSIS', '1')
    monkeypatch.setenv('PRISM_MCP_REQUESTS_PER_MINUTE', '3')
    monkeypatch.setenv('PRISM_MCP_SUBMISSIONS_PER_MINUTE', '1')
    now = 121
    monkeypatch.setattr(quota, '_now', lambda *_: now)
    events = []
    dispatched = []
    monkeypatch.setattr(activity, 'safe_record', lambda *args: events.append(args))
    monkeypatch.setattr(transport, 'call_tool', lambda name, *args, **kwargs: dispatched.append(name) or {})

    analysis = {'name': 'run_analysis', 'arguments': {'sensitive': 'private argument'}}
    assert post(client, 'tools/call', analysis).status_code == 200
    denied = post(client, 'tools/call', analysis)
    assert denied.status_code == 429 and denied.headers['Retry-After'] == '59'
    assert denied.json()['id'] == 1
    assert post(client, 'tools/list').status_code == 200
    unknown = {'name': 'private tool name', 'arguments': {'sensitive': 'private argument'}}
    assert rpc(post(client, 'tools/call', unknown))['error']['code'] == -32602
    denied = post(client, 'tools/call', unknown)
    assert denied.status_code == 429
    assert post(client, 'ping').status_code == 200
    assert [(name, outcome) for kind, name, outcome, _ in events if kind == 'mcp'] == [
        ('run_analysis', 'success'), ('run_analysis', 'throttled'), ('unknown_tool', 'throttled'),
    ]
    for sensitive in ('private argument', 'private tool name', TOKEN):
        assert sensitive not in str(events) and sensitive not in denied.text
    assert dispatched == ['run_analysis']

    other = client.post('/api/workspaces', json={'name': 'Other quota workspace'}).json()['id']
    assert client.post('/api/mcp', params={'__workspace': other}, headers=HEADERS, json={
        'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': analysis,
    }).status_code == 200
    assert post(client, 'tools/list').status_code == 429
    now = 180
    assert post(client, 'tools/call', analysis).status_code == 200
    assert post(client, 'tools/list').status_code == 200


def test_mcp_quota_store_failure_blocks_dispatch(client, monkeypatch, caplog):
    monkeypatch.setenv('PRISM_MCP_ALLOW_ANALYSIS', '1')
    monkeypatch.setattr(transport, 'call_tool', lambda *args, **kwargs: pytest.fail('Dispatched without quota'))
    monkeypatch.setattr(transport, 'list_tools', lambda **_: pytest.fail('Listed tools without quota'))
    original_clock = quota._now

    def unavailable(*_):
        raise sqlite3.OperationalError('private storage diagnostic')

    monkeypatch.setattr(quota, '_now', unavailable)
    denied = post(client, 'tools/call', {'name': 'run_analysis'})
    assert denied.status_code == 503
    assert post(client, 'tools/list').status_code == 503
    assert 'private storage diagnostic' not in denied.text + caplog.text
    assert post(client, 'ping').status_code == 200

    monkeypatch.setattr(quota, '_now', original_clock)
    monkeypatch.setenv('PRISM_MCP_REQUESTS_PER_MINUTE', '0')
    assert post(client, 'tools/call', {'name': 'run_analysis'}).status_code == 503


def test_sqlite_mcp_quota_is_atomic_across_connections(client, monkeypatch):
    monkeypatch.setenv('PRISM_MCP_REQUESTS_PER_MINUTE', '4')
    monkeypatch.setenv('PRISM_MCP_SUBMISSIONS_PER_MINUTE', '2')
    monkeypatch.setattr(quota, '_now', lambda *_: 121)
    simultaneous = Barrier(8)

    def reserve(index):
        simultaneous.wait(timeout=5)
        return quota.reserve(submission=index < 4)

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(reserve, range(8)))
    assert results.count(None) == 4
    assert results[:4].count(None) <= 2
    assert results.count(59) == 4


def test_quota_upgrade_keeps_existing_local_dataset_and_reservations(client, monkeypatch):
    monkeypatch.setattr(quota, '_now', lambda *_: 121)
    monkeypatch.setenv('PRISM_MCP_REQUESTS_PER_MINUTE', '2')
    monkeypatch.setenv('PRISM_MCP_SUBMISSIONS_PER_MINUTE', '1')
    dataset = storage.save('Before quota', pd.DataFrame({'value': [1, 2]}))
    with storage.connect() as conn:
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name='prism_mcp_quota'").fetchone()
    assert quota.reserve(submission=True) is None
    # Reopen the catalog after the first request. Initialization must not reset usage.
    with storage.connect() as conn:
        assert conn.execute('SELECT submissions FROM prism_mcp_quota').fetchone()[0] == 1
    assert quota.reserve(submission=True) == 59
    assert storage.get(dataset['id'])['name'] == 'Before quota'
