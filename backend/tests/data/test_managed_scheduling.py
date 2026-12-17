import json
from types import SimpleNamespace

import pytest

from app import managed_sources as sources,storage
from app.features.connections import repository as connections


@pytest.fixture
def catalog(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'scheduler.sqlite3')
    with connections.connection():pass
    with sources.connection():pass


def seed(conn,workspace,identifier,**values):
    state={'id':identifier,'owner':'owner','connection':'file','active_job':None,
           'next_due_at':'2000-01-01T00:00:00+00:00','current_version_id':None,**values}
    sources.execute(conn,'INSERT INTO prism_managed_sources VALUES (?,?,?)',(workspace,identifier,json.dumps(state)))


def test_candidate_batch_is_bounded_and_fair_across_tenants_and_sources(catalog):
    with sources.connection() as conn:
        for index in range(6):seed(conn,'large',f'source-{index}')
        for workspace in ['small-a','small-b','small-c']:seed(conn,workspace,'only')
    first=sources.scheduled_candidates(limit=3)
    second=sources.scheduled_candidates(limit=3)
    assert len(first)==len(second)==3
    assert len({row['workspace'] for row in first})==3
    assert {row['workspace'] for row in first+second}=={'large','small-a','small-b','small-c'}
    assert len({row['id'] for row in first+second if row['workspace']=='large'})==2


def test_candidates_filter_running_future_and_unchanged_files(catalog):
    with sources.connection() as conn:
        sources.execute(conn,'INSERT INTO prism_connections VALUES (?,?,?,?,?,?,?,?,?)',
                        ('team','file','sqlite','{}','',1,60,2,'2000'))
        seed(conn,'team','future',next_due_at='2999-01-01')
        seed(conn,'team','running',active_job='job')
        seed(conn,'team','unchanged',next_due_at=None,last_file_revision=2)
        seed(conn,'team','replaced',next_due_at=None,last_file_revision=1)
        seed(conn,'team','due')
    assert {row['id'] for row in sources.scheduled_candidates()}=={'replaced','due'}


def test_one_source_error_does_not_abort_other_candidates(monkeypatch):
    rows=[{'id':'bad','workspace':'one'},{'id':'good','workspace':'two'}]
    seen=[]
    def schedule(row):
        seen.append(row['id'])
        if row['id']=='bad':raise RuntimeError('unavailable source')
    monkeypatch.setattr(sources,'scheduled_candidates',lambda:rows)
    monkeypatch.setattr(sources,'schedule_candidate',schedule)
    sources.tick()
    assert seen==['bad','good']


def test_local_scheduler_limits_warnings_and_continues_refreshing(tmp_path, monkeypatch, caplog):
    from app import activity, report_delivery, workspaces
    from app.cluster.context import identity

    times = iter([1, 2, 3, 4, 5, 66, 67])
    current = 0
    refreshed = []

    def wait(_):
        nonlocal current
        current = next(times, None)
        return current is None

    def entries(_):
        if current in {1, 2, 66}:
            raise OSError('private connection string')
        return [{'id': 'unavailable'}, {'id': 'healthy'}]

    def tick():
        if identity().workspace == 'unavailable':
            raise RuntimeError('private source error')
        refreshed.append(identity().workspace)

    monkeypatch.setattr(sources, 'monotonic', lambda: current)
    monkeypatch.setattr(workspaces, 'local_entries', entries)
    monkeypatch.setattr(workspaces, 'local_catalog', lambda workspace, root: root / workspace)
    monkeypatch.setattr(sources, 'tick', tick)
    monkeypatch.setattr(activity, 'tick', lambda: None)
    monkeypatch.setattr(report_delivery, 'tick', lambda: None)
    sources.local_scheduler(SimpleNamespace(wait=wait, is_set=lambda: False), tmp_path / 'workspace.sqlite3')

    assert refreshed == ['healthy'] * 4
    assert caplog.text.count('could not enumerate workspaces (OSError)') == 2
    assert caplog.text.count('failed for workspace unavailable (RuntimeError)') == 2
    assert 'private' not in caplog.text
