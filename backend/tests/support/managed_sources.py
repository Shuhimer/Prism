from .connectors import configure_connectors
import json
import sqlite3
import time
import pytest
from app import storage, jobs, managed_sources as m


@pytest.fixture
def source(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    path=tmp_path/'origin.db'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE facts (id INTEGER, category VARCHAR(20), value FLOAT)')
        conn.executemany('INSERT INTO facts VALUES (?,?,?)',[(1,'a',2.0),(2,'b',3.0)])
    monkeypatch.setenv('PRISM_MANAGED_TEST_DSN','sqlite:///file:'+str(path)+'?mode=ro&uri=true')
    configure_connectors(monkeypatch, {'source':{'kind':'sqlite','dsn_env':'PRISM_MANAGED_TEST_DSN','tables':['main.facts']},'alias':{'kind':'sqlite','dsn_env':'PRISM_MANAGED_TEST_DSN','tables':['main.facts']}})
    return path


def create(connection='source',interval=None):
    return m.create(m.Create(connection=connection,table='main.facts',name='managed',refresh_interval_seconds=interval))


def refresh(identifier):
    job=m.submit_refresh(identifier)
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        state=jobs.get(job['id'])
        if state['status'] in {'succeeded','failed'}: return state
        time.sleep(.02)
    raise AssertionError('refresh did not finish')
