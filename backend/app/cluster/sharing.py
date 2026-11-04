"""Board permissions within a signed workspace; URLs never grant dataset access.

Existing boards keep workspace editing. Newly created boards are restricted until
an owner invites subjects or explicitly enables workspace access. Membership
revocation takes effect on every API request, including direct PUT requests.
"""
from typing import Literal
from urllib.parse import quote
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from . import db
from .context import enabled, identity

router = APIRouter(prefix='/api/dashboards', tags=['dashboard-sharing'])

SCHEMA = '''
CREATE TABLE IF NOT EXISTS prism_board_access (
 workspace TEXT NOT NULL,board_id TEXT NOT NULL,owner_subject TEXT NOT NULL,
 visibility TEXT NOT NULL DEFAULT 'restricted' CHECK(visibility IN ('restricted','workspace')),
 PRIMARY KEY(workspace,board_id),
 FOREIGN KEY(workspace,board_id) REFERENCES prism_dashboards(workspace,id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS prism_board_members (
 workspace TEXT NOT NULL,board_id TEXT NOT NULL,subject TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('viewer','editor')),
 PRIMARY KEY(workspace,board_id,subject),
 FOREIGN KEY(workspace,board_id) REFERENCES prism_dashboards(workspace,id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS prism_board_guests (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,board_id TEXT NOT NULL,
 recipient_workspace TEXT NOT NULL,recipient_subject TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 UNIQUE(workspace,board_id,recipient_workspace,recipient_subject),
 FOREIGN KEY(workspace,board_id) REFERENCES prism_dashboards(workspace,id) ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS prism_board_guests_recipient ON prism_board_guests(recipient_workspace,recipient_subject);
CREATE TABLE IF NOT EXISTS prism_shared_jobs (
 grant_id TEXT NOT NULL REFERENCES prism_board_guests(id) ON DELETE CASCADE,
 job_id TEXT NOT NULL REFERENCES prism_jobs(id) ON DELETE CASCADE,
 widget_id TEXT NOT NULL,revision INTEGER NOT NULL,
 PRIMARY KEY(grant_id,job_id));
INSERT INTO prism_board_access(workspace,board_id,owner_subject,visibility)
 SELECT workspace,id,actor,'workspace' FROM prism_dashboards ON CONFLICT DO NOTHING;
'''


def migrate(conn):
    conn.execute(SCHEMA)


def created(conn, identifier):
    """Call in the transaction that creates a user board, never after commit."""
    who = identity()
    conn.execute('INSERT INTO prism_board_access(workspace,board_id,owner_subject,visibility) VALUES (%s,%s,%s,\'restricted\') ON CONFLICT DO NOTHING', (who.workspace, identifier, who.subject))


def role_for(owner, visibility, member, subject):
    if owner == subject:
        return 'owner'
    if member in {'editor', 'viewer'}:
        return member
    return 'editor' if visibility == 'workspace' else None


def _access(conn, identifier, lock=False, allow_deleted=False):
    from .. import assets
    if not allow_deleted and assets.hidden(conn,'dashboard',identifier):raise HTTPException(404,'대시보드가 없거나 접근 권한이 없습니다.')
    who = identity()
    # Lock the board row for both permission changes and edits. This prevents an
    # editor write authorized before a concurrent revocation from committing later.
    row = conn.execute('SELECT id,name,widgets,revision,actor FROM prism_dashboards WHERE workspace=%s AND id=%s' + (' FOR UPDATE' if lock else ''), (who.workspace, identifier)).fetchone()
    if not row:
        raise HTTPException(404, '대시보드가 없거나 접근 권한이 없습니다.')
    policy = conn.execute('SELECT owner_subject,visibility FROM prism_board_access WHERE workspace=%s AND board_id=%s', (who.workspace, identifier)).fetchone()
    if not policy:
        # Legacy/default boards created outside the user create path retain their
        # original workspace sharing and acquire a stable owner at first access.
        conn.execute("INSERT INTO prism_board_access(workspace,board_id,owner_subject,visibility) VALUES (%s,%s,%s,'workspace') ON CONFLICT DO NOTHING", (who.workspace, identifier, row['actor']))
        policy = conn.execute('SELECT owner_subject,visibility FROM prism_board_access WHERE workspace=%s AND board_id=%s', (who.workspace, identifier)).fetchone()
    member = conn.execute('SELECT role FROM prism_board_members WHERE workspace=%s AND board_id=%s AND subject=%s', (who.workspace, identifier, who.subject)).fetchone()
    role = role_for(policy['owner_subject'], policy['visibility'], member['role'] if member else None, who.subject)
    return row, policy, role


def require(conn, identifier, action='read', lock=False):
    row, policy, role = _access(conn, identifier, lock)
    if role is None:
        raise HTTPException(404, '대시보드가 없거나 접근 권한이 없습니다.')
    if action == 'edit' and role not in {'owner', 'editor'}:
        raise HTTPException(403, '읽기 전용 대시보드입니다.')
    if action == 'owner' and role != 'owner':
        raise HTTPException(403, '소유자만 공유 권한을 변경할 수 있습니다.')
    return {key: row[key] for key in ('id', 'name', 'widgets', 'revision')} | {'role': role, 'visibility': policy['visibility']}


def decorate(conn, row):
    return require(conn, row['id'])


def filter_boards(rows):
    visible = []
    with db.connection() as conn:
        for row in rows:
            try:
                visible.append(require(conn, row['id']))
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise
    return visible


def cluster_only():
    if not enabled():
        raise HTTPException(404, '공유는 서버 워크스페이스에서 사용할 수 있습니다.')


class SharingPolicy(BaseModel):
    visibility: Literal['restricted', 'workspace']


class MemberBody(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    role: Literal['viewer', 'editor'] = 'viewer'


class RemoveMember(BaseModel):
    subject: str = Field(min_length=1, max_length=200)


@router.get('/{identifier}')
def get_board(identifier: str):
    cluster_only()
    with db.connection() as conn:
        return require(conn, identifier)


@router.get('/{identifier}/sharing')
def get_sharing(identifier: str):
    cluster_only()
    with db.connection() as conn:
        board = require(conn, identifier, 'owner')
        policy = conn.execute('SELECT owner_subject FROM prism_board_access WHERE workspace=%s AND board_id=%s', (identity().workspace, identifier)).fetchone()
        members = conn.execute('SELECT subject,role FROM prism_board_members WHERE workspace=%s AND board_id=%s ORDER BY subject', (identity().workspace, identifier)).fetchall()
        guests = conn.execute('SELECT id,recipient_workspace AS workspace,recipient_subject AS subject FROM prism_board_guests WHERE workspace=%s AND board_id=%s ORDER BY created_at', (identity().workspace, identifier)).fetchall()
        for guest in guests: guest['url'] = '/?shared=' + quote(guest['id'], safe='') + '&workspace=' + quote(guest['workspace'], safe='')
        return {'visibility': board['visibility'], 'owner': policy['owner_subject'], 'members': members, 'guests': guests, 'url': f'/?board={quote(identifier, safe="")}&workspace={quote(identity().workspace, safe="")}'}


@router.put('/{identifier}/sharing')
def update_sharing(identifier: str, body: SharingPolicy):
    cluster_only()
    with db.connection() as conn:
        require(conn, identifier, 'owner', lock=True)
        conn.execute('UPDATE prism_board_access SET visibility=%s WHERE workspace=%s AND board_id=%s', (body.visibility, identity().workspace, identifier))
    return get_sharing(identifier)


@router.put('/{identifier}/members')
def invite_member(identifier: str, body: MemberBody):
    cluster_only()
    with db.connection() as conn:
        require(conn, identifier, 'owner', lock=True)
        policy = conn.execute('SELECT owner_subject FROM prism_board_access WHERE workspace=%s AND board_id=%s', (identity().workspace, identifier)).fetchone()
        if body.subject == policy['owner_subject']:
            raise HTTPException(422, '소유자의 권한은 변경할 수 없습니다.')
        conn.execute('INSERT INTO prism_board_members(workspace,board_id,subject,role) VALUES (%s,%s,%s,%s) ON CONFLICT(workspace,board_id,subject) DO UPDATE SET role=excluded.role', (identity().workspace, identifier, body.subject, body.role))
    return get_sharing(identifier)


@router.delete('/{identifier}/members')
def revoke_member(identifier: str, body: RemoveMember):
    cluster_only()
    with db.connection() as conn:
        require(conn, identifier, 'owner', lock=True)
        conn.execute('DELETE FROM prism_board_members WHERE workspace=%s AND board_id=%s AND subject=%s', (identity().workspace, identifier, body.subject))
    return get_sharing(identifier)


class GuestBody(BaseModel):
    workspace: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=200)


@router.put('/{identifier}/guests')
def invite_guest(identifier: str, body: GuestBody):
    """Invite one authenticated identity; no raw dataset or workspace membership."""
    from uuid import uuid4
    cluster_only()
    if body.workspace == identity().workspace:
        raise HTTPException(422, '같은 워크스페이스 사용자는 구성원 초대로 추가해 주세요.')
    with db.connection() as conn:
        require(conn, identifier, 'owner', lock=True)
        conn.execute('INSERT INTO prism_board_guests(id,workspace,board_id,recipient_workspace,recipient_subject) VALUES (%s,%s,%s,%s,%s) ON CONFLICT(workspace,board_id,recipient_workspace,recipient_subject) DO NOTHING', (uuid4().hex, identity().workspace, identifier, body.workspace, body.subject))
    return get_sharing(identifier)


@router.delete('/{identifier}/guests/{grant_id}')
def revoke_guest(identifier: str, grant_id: str):
    cluster_only()
    with db.connection() as conn:
        require(conn, identifier, 'owner', lock=True)
        conn.execute('DELETE FROM prism_board_guests WHERE id=%s AND workspace=%s AND board_id=%s', (grant_id, identity().workspace, identifier))
    return get_sharing(identifier)
