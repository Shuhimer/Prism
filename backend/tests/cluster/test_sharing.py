"""Authorization, not just UI hiding, protects dashboard collaboration."""
from uuid import uuid4
import pytest
from app.cluster.sharing import role_for


@pytest.mark.parametrize('owner,visibility,member,subject,expected', [
    ('alice', 'restricted', None, 'alice', 'owner'),
    ('alice', 'restricted', None, 'bob', None),
    ('alice', 'restricted', 'viewer', 'bob', 'viewer'),
    ('alice', 'restricted', 'editor', 'bob', 'editor'),
    ('alice', 'workspace', None, 'bob', 'editor'),
    ('alice', 'workspace', 'viewer', 'bob', 'viewer'),
    ('alice', 'workspace', 'viewer', 'alice', 'owner'),
])
def test_board_role_policy(owner, visibility, member, subject, expected):
    assert role_for(owner, visibility, member, subject) == expected


def test_board_invite_write_denial_revocation_and_workspace_isolation(cluster):
    workspace = 'sharing-' + uuid4().hex
    identifier = uuid4().hex
    with cluster['client'](workspace) as owner, cluster['client'](workspace, 18081) as viewer, cluster['client']('other-' + workspace) as outsider:
        viewer.headers['Authorization'] = 'Bearer ' + cluster['token'](workspace, 'viewer')
        path = '/api/dashboards/' + identifier
        created = owner.put(path, json={'name': 'Private board', 'widgets': []})
        assert created.status_code == 200, created.text
        board = created.json()
        assert board['role'] == 'owner'
        assert viewer.get(path).status_code == 404
        assert identifier not in [b['id'] for b in viewer.get('/api/dashboards').json()]
        assert outsider.get(path).status_code == 404
        assert owner.put(path + '/members', json={'subject': 'viewer', 'role': 'viewer'}).status_code == 200
        assert viewer.get(path).json()['role'] == 'viewer'
        edit = {'name': 'Unapproved', 'widgets': [], 'revision': board['revision']}
        assert viewer.put(path, json=edit).status_code == 403
        assert viewer.put(path + '/members', json={'subject': 'third', 'role': 'editor'}).status_code == 403
        assert viewer.put(path + '/sharing', json={'visibility': 'workspace'}).status_code == 403
        assert owner.put(path + '/members', json={'subject': 'viewer', 'role': 'editor'}).status_code == 200
        updated = viewer.put(path, json=edit)
        assert updated.status_code == 200, updated.text
        # Last editor is not promoted to owner.
        assert viewer.get(path + '/sharing').status_code == 403
        assert owner.get(path + '/sharing').json()['owner'] == 'user'
        revoked = owner.request('DELETE', path + '/members', json={'subject': 'viewer'})
        assert revoked.status_code == 200, revoked.text
        assert viewer.get(path).status_code == 404
        edit['revision'] = updated.json()['revision']
        assert viewer.put(path, json=edit).status_code == 404
        assert outsider.put(path + '/members', json={'subject': 'viewer', 'role': 'editor'}).status_code == 404
        assert owner.put(path + '/sharing', json={'visibility': 'workspace'}).status_code == 200
        assert viewer.get(path).json()['role'] == 'editor'
