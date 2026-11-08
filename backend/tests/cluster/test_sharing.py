"""Authorization, not just UI hiding, protects dashboard collaboration."""
import pytest
from app.cluster.sharing import role_for
from ..support.sharing_scenarios import exercise_board_authorization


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
    exercise_board_authorization(cluster)
