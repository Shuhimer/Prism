"""Public execution receipts, never provider reasoning or raw tool arguments."""
import json
from datetime import datetime, timezone
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

_local_job = ContextVar('agent_progress_job', default=None)


@contextmanager
def job_scope(identifier):
    token = _local_job.set(identifier)
    try:
        yield
    finally:
        _local_job.reset(token)


class AgentCancelled(RuntimeError):
    pass


def check_cancelled():
    if _local_job.get():
        from .. import storage
        with storage.connect() as conn:
            row = conn.execute('SELECT status FROM jobs WHERE id=?', (_local_job.get(),)).fetchone()
        if row and row[0] == 'cancelled':
            raise AgentCancelled('Agent job cancelled')


def publish(events):
    check_cancelled()
    from ..cluster.context import enabled, attempt
    if enabled():
        current = attempt()
        if current is None:
            return
        from ..cluster import db, repository
        from psycopg.types.json import Jsonb
        with db.connection() as conn:
            repository.guard(conn)
            conn.execute('UPDATE prism_jobs SET result=%s,updated_at=now() WHERE id=%s',
                         (Jsonb({'progress': events}), current.job_id))
    elif _local_job.get():
        from .. import storage
        with storage.connect() as conn:
            conn.execute("UPDATE jobs SET result=?,updated_at=? WHERE id=? AND status='running'",
                         (json.dumps({'progress': events}), datetime.now(timezone.utc).isoformat(), _local_job.get()))


class Progress:
    def __init__(self):
        self.events = []

    def add(self, phase, summary, *, tool=None, steps=None):
        event = {'id': uuid4().hex, 'phase': phase, 'summary': summary}
        if tool:
            event['tool'] = tool
        if steps:
            event['steps'] = steps
        self.events.append(event)
        self.events[:] = self.events[-64:]
        publish(self.events)


def receipt(name, result):
    """Only factual, allowlisted aggregate counts; no arbitrary model/tool text."""
    if name == 'app_operation':
        return ('App job submitted.' if isinstance(result.get('result'),dict) and result['result'].get('status') in {'queued','running'} else 'App change saved.') if result.get('changed') else 'App state checked.'
    if name == 'open_app':return 'Navigation ready.'
    if name == 'discover_workspace_relationships':return 'Workspace connection candidates checked; no relationships applied.'
    if name == 'inspect_relationship':return 'Key matching checked within the reported data scope.'
    if name == 'plan_connected_analysis':return 'Connection plan validated; no dataset created yet.'
    if name == 'run_connected_analysis':return 'Connected analysis preparation submitted; output is not yet verified.'
    if name == 'workspace_metadata':return 'Workspace metadata checked.'
    if name == 'dataset_metadata':
        return f"Metadata checked: {len(result.get('columns', []))} columns; {result.get('rows', 0)} filtered rows."
    if name == 'run_analysis':
        return 'Analysis submitted. Results are not yet verified.'
    if name == 'get_analysis_result':
        return 'Analysis job status and available result summary checked.'
    if name == 'apply_visualization':
        return 'Workspace command validated. Client application is pending.'
    if name.startswith('propose_'):
        return 'Draft validated. It has not been applied.'
    return 'Tool result received and added to the next model step.'
