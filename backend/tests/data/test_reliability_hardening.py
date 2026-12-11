"""Atomic Parquet publication, stale spool sweeping and job runner limits."""
import importlib
import json
import os
import time

import pandas as pd
import pytest

from app import jobs, storage


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.db')
    with storage.connect():
        pass
    return tmp_path


def test_atomic_path_publishes_only_on_success(tmp_path):
    target = tmp_path / 'out.parquet'
    with storage.atomic_path(target) as partial:
        assert partial.name == 'out.parquet.partial'
        partial.write_bytes(b'x')
        assert not target.exists()
    assert target.read_bytes() == b'x' and not partial.exists()


def test_atomic_path_removes_partial_and_keeps_existing_on_failure(tmp_path):
    target = tmp_path / 'out.parquet'
    target.write_bytes(b'old')
    with pytest.raises(RuntimeError):
        with storage.atomic_path(target) as partial:
            partial.write_bytes(b'new')
            raise RuntimeError('boom')
    assert target.read_bytes() == b'old' and not partial.exists()


def test_save_leaves_no_partial_files(catalog):
    storage.save('t', pd.DataFrame({'a': [1, 2]}))
    assert not list((catalog / 'files').glob('*.partial'))
    assert list((catalog / 'files').glob('*.parquet'))


def _age(path, hours):
    stamp = time.time() - hours * 3600
    os.utime(path, (stamp, stamp))


def test_sweep_removes_only_stale_files(catalog):
    uploads, files = catalog / 'uploads', catalog / 'files'
    uploads.mkdir(); files.mkdir()
    old, fresh = uploads / 'old.csv', uploads / 'fresh.csv'
    old_partial, fresh_partial, final = files / 'a.partial', files / 'b.partial', files / 'c.parquet'
    for path in (old, fresh, old_partial, fresh_partial, final): path.write_bytes(b'x')
    for path in (old, old_partial, final): _age(path, 48)
    assert jobs.sweep_stale_uploads(24) == 2
    assert not old.exists() and not old_partial.exists()
    assert fresh.exists() and fresh_partial.exists() and final.exists()


def test_sweep_protects_inputs_of_active_jobs(catalog):
    uploads = catalog / 'uploads'; uploads.mkdir()
    active, done = uploads / 'active.csv', uploads / 'done.csv'
    for path in (active, done): path.write_bytes(b'x'); _age(path, 72)
    with storage.connect() as conn:
        for identifier, status, path in (('j1', 'running', active), ('j2', 'failed', done)):
            jobs.create_job(conn, identifier, 'upload')
            conn.execute('UPDATE jobs SET status=? WHERE id=?', (status, identifier))
            conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)', (identifier, json.dumps({'input_file': str(path)})))
    assert jobs.sweep_stale_uploads(24) == 1
    assert active.exists() and not done.exists()


def test_sweep_hours_env_override(catalog, monkeypatch):
    uploads = catalog / 'uploads'; uploads.mkdir()
    path = uploads / 'a.csv'; path.write_bytes(b'x'); _age(path, 3)
    assert jobs.sweep_stale_uploads() == 0
    monkeypatch.setenv('PRISM_UPLOAD_SWEEP_HOURS', '2')
    assert jobs.sweep_stale_uploads() == 1


def test_recover_interrupted_removes_input_file(catalog):
    uploads = catalog / 'uploads'; uploads.mkdir()
    path = uploads / 'x.csv'; path.write_bytes(b'x')
    with storage.connect() as conn:
        jobs.create_job(conn, 'j1', 'upload')
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)', ('j1', json.dumps({'input_file': str(path)})))
    jobs.recover_interrupted()
    assert not path.exists()
    assert jobs.get('j1')['status'] == 'failed'


def test_upload_job_references_input_file():
    refs = jobs.dataset_references('upload', ('name.csv', __import__('pathlib').Path('/tmp/x.csv'), True))
    assert refs == {'input_file': '/tmp/x.csv'}


@pytest.mark.parametrize('workers,pending,expected', [(None, None, (2, 8)), ('4', '16', (4, 16)), ('0', '-1', (2, 8)), ('abc', '99999', (2, 8))])
def test_job_capacity_env(monkeypatch, workers, pending, expected):
    for name, value in (('PRISM_JOB_WORKERS', workers), ('PRISM_JOB_PENDING', pending)):
        monkeypatch.delenv(name, raising=False) if value is None else monkeypatch.setenv(name, value)
    try:
        module = importlib.reload(jobs)
        assert (module.JOB_WORKERS, module.JOB_PENDING) == expected
        assert module.EXECUTOR._max_workers == expected[0]
    finally:
        monkeypatch.undo()
        importlib.reload(jobs)
