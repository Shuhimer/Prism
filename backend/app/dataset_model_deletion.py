"""Transactional model removal as part of an explicitly confirmed dataset cascade."""
import json
from . import assets
from .cluster.context import enabled,identity


def referencing(conn,targets):
    table='prism_models' if enabled() else 'models'
    if enabled():
        present=conn.execute("SELECT to_regclass('prism_models') AS name").fetchone()['name']
    else:present=conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='models'").fetchone()
    if not present:return []
    rows=assets.execute(conn,f'SELECT id,name,artifact,digest,signature FROM {table}'+(' WHERE workspace=?' if enabled() else ''),(identity().workspace,) if enabled() else ()).fetchall()
    return sorted([dict(row) for row in rows if any(assets.contains(row['artifact'],target) for target in targets)],key=lambda row:row['id'])


def active_reasons(conn,model_ids):
    if not model_ids:return set()
    if enabled():
        rows=assets.execute(conn,"SELECT kind,payload FROM prism_jobs WHERE workspace=? AND status IN ('queued','running')",(identity().workspace,)).fetchall()
    else:
        rows=conn.execute("SELECT j.kind,p.pins AS payload FROM jobs j LEFT JOIN job_dataset_pins p ON p.job_id=j.id WHERE j.status IN ('queued','running')").fetchall()
    reasons=set()
    for row in rows:
        payload=json.loads(row['payload']) if isinstance(row['payload'],str) else row['payload']
        if any(assets.contains(payload,identifier) for identifier in model_ids):reasons.add('active_job')
        if row['kind']=='predict' and (not isinstance(payload,dict) or not payload.get('model_id')):reasons.add('unscoped_active_job')
    return reasons


def remove(conn,models):
    table='prism_models' if enabled() else 'models'
    for model in models:
        assets.execute(conn,f'DELETE FROM {table} WHERE id=?'+(' AND workspace=?' if enabled() else ''),(model['id'],identity().workspace) if enabled() else (model['id'],))
