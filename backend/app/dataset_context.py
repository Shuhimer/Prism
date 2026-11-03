"""Direct-parent freshness and user-declared semantics, without automatic reruns."""
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from . import accounts, storage
from .cluster.context import identity
router = APIRouter(prefix='/api/datasets', tags=['dataset-context'])
SCHEMA = '''CREATE TABLE IF NOT EXISTS prism_dataset_semantics (
 workspace TEXT NOT NULL, dataset_id TEXT NOT NULL, revision INTEGER NOT NULL,
 content TEXT NOT NULL, PRIMARY KEY(workspace,dataset_id));'''
def migrate(conn): conn.execute(SCHEMA)


@router.get('/{identifier}/input-status')
def input_status(identifier: str):
    storage.get(identifier)
    definition = storage.definition(identifier)
    result = []
    for dep in definition.get('pinned_dependencies', []):
        try:
            current = storage.resolve_identifier(dep['dataset_id'])
            storage.get(dep['dataset_id'])
            result.append({'dataset_id': dep['dataset_id'], 'used_version': dep['version_id'],
                           'current_version': current, 'status': 'unchanged' if current == dep['version_id'] else 'changed'})
        except HTTPException:
            result.append({'status': 'unavailable'})
    return {'inputs': result, 'automatic_rerun': False}


class Semantics(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(default=0, ge=0)
    expected_version: str = Field(max_length=200)
    observation_unit: Literal['unknown', 'independent', 'time', 'grouped'] = 'unknown'
    description: str = Field(default='', max_length=2000)
    units: dict[str, str] = Field(default_factory=dict, max_length=2000)


def read(identifier):
    storage.get(identifier)
    with accounts.connection() as conn:
        row = accounts.execute(conn, 'SELECT revision,content FROM prism_dataset_semantics WHERE workspace=? AND dataset_id=?', (identity().workspace, identifier)).fetchone()
    if not row: return {'revision': 0, 'observation_unit': 'unknown', 'description': '', 'units': {}, 'declared_by': None, 'expected_version': storage.resolve_identifier(identifier)}
    value=json.loads(row['content'])
    current=storage.resolve_identifier(identifier)
    return {**value, 'revision':row['revision'], 'declared_version':value['expected_version'],
            'expected_version':current, 'stale':value['expected_version']!=current}


@router.get('/{identifier}/semantics')
def get_semantics(identifier: str): return read(identifier)


@router.put('/{identifier}/semantics')
def put_semantics(identifier: str, spec: Semantics):
    profile = storage.get(identifier)
    columns = {c['name'] for c in profile['columns']}
    if any(k not in columns or len(v)>120 for k,v in spec.units.items()): raise HTTPException(422, 'Check column names and units (120 characters maximum).')
    with accounts.connection(write=True) as conn:
        if storage.resolve_identifier(identifier) != spec.expected_version: raise HTTPException(409, 'Dataset changed. Reload before saving semantics.')
        row = accounts.execute(conn, 'SELECT revision FROM prism_dataset_semantics WHERE workspace=? AND dataset_id=?', (identity().workspace, identifier)).fetchone()
        if (row['revision'] if row else 0) != spec.revision: raise HTTPException(409, 'Semantics changed. Reload before saving.')
        value = {**spec.model_dump(exclude={'revision'}), 'declared_by': identity().subject, 'declared_at': accounts.now()}
        accounts.execute(conn, '''INSERT INTO prism_dataset_semantics VALUES (?,?,?,?) ON CONFLICT(workspace,dataset_id)
            DO UPDATE SET revision=excluded.revision,content=excluded.content''', (identity().workspace,identifier,spec.revision+1,json.dumps(value)))
    return {**value, 'revision':spec.revision+1}
