from contextlib import nullcontext

import pytest
from fastapi import HTTPException

from app import accounts, assets
from app.api import directory
from app.cluster.context import scope
from ..support.database_files import client


def create_schedule(client):
    assets.save_local('board', 'Report', [], None)
    response = client.put('/api/report-schedules/schedule', json={
        'board_id': 'board', 'name': 'Daily', 'recipients': ['user@example.com'], 'enabled': False,
    })
    assert response.status_code == 200, response.text


def create_member(subject, name, workspace='local', status='active'):
    with accounts.connection(write=True) as conn:
        timestamp = accounts.now()
        accounts.execute(conn, 'INSERT INTO prism_accounts VALUES (?,?,?,?,?,?,?,?,?)', (
            workspace, subject, name, '{}', 'member', status, 1, timestamp, timestamp,
        ))


def test_local_search_resolution_and_pagination(client):
    create_schedule(client)
    create_member('a', 'Sales_100% analyst')
    create_member('b', 'Sales representative')
    create_member('c', 'Sales assistant', status='suspended')
    create_member('d', 'Sales director', workspace='other')
    context = {'board_id': 'board', 'purpose': 'transfer'}
    params = {**context, 'q': 'Sales', 'limit': 1}
    first = client.get('/api/directory/people', params=params)
    assert first.status_code == 200, first.text
    assert first.json()['next_cursor'] == 'a'
    assert first.json()['items'][0]['subject'] == 'a'
    second = client.get('/api/directory/people', params={**params, 'cursor': 'a'}).json()
    assert [p['subject'] for p in second['items']] == ['b']
    assert second['next_cursor'] is None
    literal = client.get('/api/directory/people', params={**context, 'q': '_100%'}).json()
    assert [p['subject'] for p in literal['items']] == ['a']
    assert client.get('/api/directory/units', params=context).json()['items'] == []
    assert client.get('/api/directory/people', params={**context, 'unit_id': 'sales'}).json()['items'] == []
    resolved = client.post('/api/directory/resolve', json={**context, 'subjects': ['d', 'b', 'a', 'b', 'c']}).json()
    assert [p['subject'] for p in resolved['items']] == ['b', 'a']
    assert set(resolved['items'][0]) <= {'subject', 'display_name', 'unit_name'}


def test_read_authorization_precedes_provider(client, monkeypatch):
    create_schedule(client)
    monkeypatch.setattr(directory.directory_provider, 'external_query', lambda *a, **k: pytest.fail('Provider called'))
    assert client.get('/api/directory/units', params={'purpose': 'transfer', 'board_id': 'missing'}).status_code == 404
    assert client.get('/api/directory/people', params={'purpose': 'share', 'board_id': 'board'}).status_code == 404
    with scope('reader', 'local'), pytest.raises(HTTPException) as exc:
        directory.people('transfer', 'board')
    assert exc.value.status_code == 403

    monkeypatch.setattr(directory.sharing, 'cluster_only', lambda: None)
    monkeypatch.setattr(directory.db, 'connection', nullcontext)

    def deny(conn, board_id, role):
        assert (board_id, role) == ('board', 'owner')
        raise HTTPException(403, 'Owner required')

    monkeypatch.setattr(directory.sharing, 'require', deny)
    assert client.post('/api/directory/resolve', json={
        'purpose': 'share', 'board_id': 'board', 'subjects': ['a']
    }).status_code == 403


def test_external_directory_preserves_workspace_identity_and_transfer_eligibility(client, monkeypatch):
    create_schedule(client)
    create_member('employee-1', 'Registered account')

    def query(operation, *, workspace, actor, purpose, board_id, params):
        assert (workspace, actor, board_id) == ('local', 'local', 'board')
        if operation == 'units':
            assert params['parent_id'] == 'head'
            return {'items': [{'id': 'division', 'name': 'Division'}], 'next_cursor': None}
        return {
            'items': [{'subject': 'prelogin', 'display_name': 'New hire'},
                      {'subject': 'employee-1', 'display_name': 'Employee', 'unit_name': 'Sales'}],
            'next_cursor': None if operation == 'resolve' else 'more',
        }

    monkeypatch.setattr(directory.directory_provider, 'external_query', query)
    transfer = {'board_id': 'board', 'purpose': 'transfer'}
    response = client.get('/api/directory/people', params=transfer).json()
    assert response['items'] == [{'subject': 'employee-1', 'display_name': 'Employee', 'unit_name': 'Sales'}]
    assert response['next_cursor'] == 'more'
    assert client.post('/api/directory/resolve', json={**transfer, 'subjects': ['prelogin']}).json()['items'] == []
    assert client.get('/api/directory/units', params={**transfer, 'parent_id': 'head'}).json()['items'][0]['id'] == 'division'

    monkeypatch.setattr(directory.sharing, 'cluster_only', lambda: None)
    monkeypatch.setattr(directory.db, 'connection', nullcontext)
    monkeypatch.setattr(directory.sharing, 'require', lambda conn, board_id, role: None)
    response = client.get('/api/directory/people', params={**transfer, 'purpose': 'share'}).json()
    assert [p['subject'] for p in response['items']] == ['prelogin', 'employee-1']
