"""History expiry removes transport copies without deleting saved result jobs."""
import json
import pytest
from fastapi import HTTPException
from app import agent_runs as runs,jobs,storage
from app.features.agent_support.run_retention import redact_run


@pytest.fixture
def catalog(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    with storage.use_catalog(tmp_path/'retention.sqlite'):
        with runs.connection():pass
        yield


def insert(identifier,kind='agent_chat',run_id='run-a',status='succeeded'):
    with storage.connect() as conn:
        jobs.create_job(conn,identifier,kind)
        conn.execute('UPDATE jobs SET status=?,result=?,error=? WHERE id=?',(status,json.dumps({'value':{'task_summary':'private-summary','question':'private-question'}}),'private-error',identifier))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',(identifier,json.dumps({'_agent_run':run_id,'spec':{'user_answers':['private-answer'],'images':['private-image']}})))


def snapshot(conn,identifier):
    row=conn.execute('SELECT j.status,j.result,j.error,p.pins FROM jobs j JOIN job_dataset_pins p ON p.job_id=j.id WHERE j.id=?',(identifier,)).fetchone()
    return dict(row)


def test_redaction_cleans_every_terminal_phase_and_preserves_children(catalog):
    for identifier,status in [('phase-a','succeeded'),('phase-b','failed'),('phase-c','cancelled')]:insert(identifier,status=status)
    insert('analysis','analysis');insert('prep','prepare');insert('other',run_id='run-b')
    with runs.connection(write=True) as conn:
        before={key:snapshot(conn,key) for key in ('analysis','prep','other')}
        assert redact_run(conn,'run-a')==3
        for key in ('phase-a','phase-b','phase-c'):
            value=snapshot(conn,key)
            assert 'private-' not in json.dumps(value)
            assert json.loads(value['pins'])=={'_agent_run':'run-a','_history_redacted':True}
            assert json.loads(value['result'])=={'history_redacted':True}
        assert all(snapshot(conn,key)==value for key,value in before.items())


def test_active_phase_prevents_partial_cleanup(catalog):
    insert('done');insert('running',status='running')
    with pytest.raises(HTTPException) as error:
        with runs.connection(write=True) as conn:redact_run(conn,'run-a')
    assert error.value.status_code==409
    with runs.connection() as conn:
        assert 'private-summary' in snapshot(conn,'done')['result']


def test_cleanup_and_history_deletion_share_rollback(catalog):
    insert('done')
    with pytest.raises(RuntimeError):
        with runs.connection(write=True) as conn:
            assert redact_run(conn,'run-a')==1
            raise RuntimeError('Simulate history transaction failure')
    with runs.connection() as conn:assert 'private-summary' in snapshot(conn,'done')['result']


def insert_run(identifier='run-a',state='completed',days=40):
    from datetime import datetime,timezone,timedelta
    stamp=(datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
    with runs.connection(write=True) as conn:
        conn.execute('INSERT INTO prism_agent_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                     (identifier,'local','local',json.dumps({'message':'private-goal','context':{'page':'builder'}}),json.dumps({'task_summary':'private-summary'}),state,1,None,1,2,100,None,stamp,stamp))


def test_delete_api_cleans_transport_copies_in_same_operation(catalog):
    insert_run();insert('phase');insert('saved-analysis','analysis')
    assert runs.delete('run-a')=={'deleted':True}
    with runs.connection() as conn:
        assert conn.execute('SELECT 1 FROM prism_agent_runs WHERE id=?',('run-a',)).fetchone() is None
        assert 'private-' not in json.dumps(snapshot(conn,'phase'))
        assert 'private-summary' in snapshot(conn,'saved-analysis')['result']


def test_scheduled_retention_skips_active_phase_and_removes_other_expired_runs(catalog):
    insert_run('blocked',state='paused');insert('running',run_id='blocked',status='running')
    insert_run('expired',state='waiting_user');insert('done',run_id='expired')
    insert_run('recent',days=1);insert('recent-job',run_id='recent')
    runs.purge_expired()
    with runs.connection() as conn:
        assert {row['id'] for row in conn.execute('SELECT id FROM prism_agent_runs')}=={'blocked','recent'}
        assert 'private-' not in json.dumps(snapshot(conn,'done'))
        assert 'private-summary' in snapshot(conn,'running')['result']
        assert 'private-summary' in snapshot(conn,'recent-job')['result']
