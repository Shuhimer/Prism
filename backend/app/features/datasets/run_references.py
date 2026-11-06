"""Protect managed physical versions retained by durable AI tasks from automatic GC.

This is deliberately not part of explicit asset deletion: users may still remove
assets under the existing policy, after which run authorization refuses resume.
"""
import json
from datetime import timedelta
from ... import accounts, activity
from ...cluster.context import enabled, identity

def retained_dataset_ids(conn):
    names = {r['tablename'] for r in conn.execute('SELECT tablename FROM pg_tables WHERE schemaname=current_schema()')} if enabled() else {
        r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if 'prism_agent_runs' not in names:
        return set()
    from ...ai_policy import Policy
    days = Policy().run_retention_days
    if 'prism_ai_policy' in names:
        row = accounts.execute(conn, 'SELECT settings FROM prism_ai_policy WHERE workspace=?', (identity().workspace,)).fetchone()
        if row:
            days = Policy(**json.loads(row['settings'])).run_retention_days
    cutoff = (activity.now() - timedelta(days=days)).isoformat()
    query = "SELECT request,reply FROM prism_agent_runs WHERE workspace=? AND (state IN ('queued','submitting','running','waiting_jobs') OR updated_at>=?)"
    identifiers = set()
    for row in accounts.execute(conn, query, (identity().workspace, cutoff)):
        for field in ('request', 'reply'):
            value = json.loads(row[field]) if isinstance(row[field], str) else row[field]
            pins = value.get('_dataset_pins', {})
            identifiers.update(item for item in (*pins.keys(), *pins.values()) if isinstance(item, str))
            ledger = value.get('task_references') or {}
            for reference in ledger.get('references', []):
                if reference.get('kind') == 'dataset':
                    identifiers.update(reference[key] for key in ('id', 'version_id') if isinstance(reference.get(key), str))
                if isinstance(reference.get('dataset_id'), str):
                    identifiers.add(reference['dataset_id'])
    return identifiers
