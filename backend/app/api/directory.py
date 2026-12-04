"""Purpose-scoped lookups for workspace principals. Grants remain separate writes."""
from typing import Annotated, Generic, Literal, TypeVar

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .. import accounts
from ..cluster import db, sharing
from ..cluster.context import identity
from ..features import directory_provider

router = APIRouter(prefix='/api/directory', tags=['directory'])
Purpose = Literal['share', 'transfer']
Identifier = Annotated[str, Field(min_length=1, max_length=200, pattern=r'^[^\x00]+$')]
Cursor = Annotated[str, Field(min_length=1, max_length=512, pattern=r'^[^\x00]+$')]
PageSize = Annotated[int, Query(ge=1, le=30)]


Item = TypeVar('Item')


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    next_cursor: str | None = None


class Resolution(BaseModel):
    model_config = ConfigDict(extra='forbid')
    board_id: Identifier
    purpose: Purpose
    subjects: list[Identifier] = Field(min_length=1, max_length=100)


def authorize(purpose: Purpose, board_id: str):
    if purpose == 'share':
        sharing.cluster_only()
        with db.connection() as conn:
            sharing.require(conn, board_id, 'owner')
    else:
        accounts.require_admin()
        with accounts.connection() as conn:
            schedule = accounts.execute(conn, """
                SELECT 1 FROM prism_report_schedules WHERE workspace=? AND board_id=? LIMIT 1
            """, (identity().workspace, board_id)).fetchone()
        if not schedule:
            raise HTTPException(404, 'Report schedule not found.')


def registered_people(subjects):
    if not subjects:
        return []
    placeholders = ','.join('?' for _ in subjects)
    with accounts.connection() as conn:
        rows = accounts.execute(conn, f"""
            SELECT subject,display_name FROM prism_accounts
            WHERE workspace=? AND status='active' AND subject IN ({placeholders})
        """, (identity().workspace, *subjects)).fetchall()
    return [dict(row) for row in rows]


def external_page(operation, purpose, board_id, **params):
    authorize(purpose, board_id)
    who = identity()
    return directory_provider.external_query(operation, workspace=who.workspace, actor=who.subject,
                                             purpose=purpose, board_id=board_id, params=params)


@router.get('/people', response_model=Page[directory_provider.Person])
def people(purpose: Purpose, board_id: Identifier, q: Annotated[str, Query(max_length=200, pattern=r'^[^\x00]*$')] = '',
           unit_id: Identifier | None = None, cursor: Cursor | None = None, limit: PageSize = 30):
    page = external_page('people', purpose, board_id, q=q, unit_id=unit_id, cursor=cursor, limit=limit)
    if page is not None:
        items = page['items']
        if purpose == 'transfer':
            active = {row['subject'] for row in registered_people([person['subject'] for person in items])}
            items = [person for person in items if person['subject'] in active]
        else:
            items = [person for person in items if person['subject'] != identity().subject]
        return {'items': items, 'next_cursor': page['next_cursor']}

    if unit_id:
        return {'items': [], 'next_cursor': None}
    literal = q.lower().replace('!', '!!').replace('%', '!%').replace('_', '!_')
    pattern = f'%{literal}%'
    where = """workspace=? AND status='active' AND subject>?
               AND (lower(subject) LIKE ? ESCAPE '!' OR lower(display_name) LIKE ? ESCAPE '!')"""
    args = [identity().workspace, cursor or '', pattern, pattern]
    if purpose == 'share':
        where += ' AND subject<>?'
        args.append(identity().subject)
    with accounts.connection() as conn:
        rows = accounts.execute(conn, f"""
            SELECT subject,display_name FROM prism_accounts WHERE {where} ORDER BY subject LIMIT ?
        """, (*args, limit + 1)).fetchall()
    return {'items': [dict(row) for row in rows[:limit]],
            'next_cursor': rows[limit - 1]['subject'] if len(rows) > limit else None}


@router.get('/units', response_model=Page[directory_provider.Unit])
def units(purpose: Purpose, board_id: Identifier, parent_id: Identifier | None = None,
          cursor: Cursor | None = None, limit: PageSize = 30):
    page = external_page('units', purpose, board_id, parent_id=parent_id, cursor=cursor, limit=limit)
    return page if page is not None else {'items': [], 'next_cursor': None}


@router.post('/resolve', response_model=Page[directory_provider.Person])
def resolve(body: Resolution):
    subjects = list(dict.fromkeys(body.subjects))
    page = external_page('resolve', body.purpose, body.board_id, subjects=subjects)
    if page is None:
        items = registered_people(subjects)
    else:
        items = page['items']
        if body.purpose == 'transfer':
            active = {person['subject'] for person in registered_people(subjects)}
            items = [person for person in items if person['subject'] in active]
    by_id = {person['subject']: person for person in items}
    return {'items': [by_id[subject] for subject in subjects if subject in by_id], 'next_cursor': None}
