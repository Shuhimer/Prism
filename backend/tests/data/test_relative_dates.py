"""Execution-time relative recipes, typed binding, validation and refresh reuse."""
from datetime import datetime,date,timezone
import pytest
from pydantic import ValidationError
from app.features.connections.query.spec import Parameter,QuerySpec,resolve
from ..support.managed_sources import source,refresh
from ..support.database_files import client

CLOCK=datetime(2026,11,7,4,5,6,tzinfo=timezone.utc)

def resolved(expression,zone='Asia/Seoul',format='native',instant=CLOCK):
    spec=QuerySpec(connection='db',sql='SELECT * FROM main.facts WHERE dt=:dt',timezone=zone,parameters={'dt':{'source':'relative','value':expression,'format':format}})
    return resolve(spec,instant)[0]['dt']

@pytest.mark.parametrize('expression,expected',[
 ('today',date(2026,11,7)),('today -10d',date(2026,10,28)),('TODAY + 2w - 1d',date(2026,11,20)),
 ('now',datetime(2026,11,7,13,5,6)),('now -1h -30m +2s',datetime(2026,11,7,11,35,8)),
 ('today -1h',datetime(2026,11,6,23)),('today +0h',datetime(2026,11,7)),
])
def test_relative_native_types_and_offsets(expression,expected):assert resolved(expression)==expected

@pytest.mark.parametrize('format,expected',[
 ('compact_date','20261028'),('compact_datetime','20261028000000'),('iso','2026-10-28'),
])
def test_relative_date_output_formats(format,expected):assert resolved('today -10d',format=format)==expected


def test_zones_and_dst_use_calendar_days_and_elapsed_hours():
    assert resolved('today',zone='America/Los_Angeles')==date(2026,11,6)
    spring=datetime(2026,3,8,7,30,tzinfo=timezone.utc)  # 03:30 EDT, after the missing hour.
    assert resolved('now -1h',zone='America/New_York',format='iso',instant=spring)=='2026-03-08T01:30:00-05:00'
    assert resolved('now -1d',zone='America/New_York',format='iso',instant=spring)=='2026-03-07T03:30:00-05:00'
    autumn=datetime(2026,11,1,6,30,tzinfo=timezone.utc)
    assert resolved('now -1h',zone='America/New_York',format='iso',instant=autumn)=='2026-11-01T01:30:00-04:00'

@pytest.mark.parametrize('expression',[
 '', 'toady -10d','today 10d','now -1month','now -1.5h','today; DROP TABLE facts',
 '__import__("os")','today -36601d','now +999999999999999999999999999s',
 'today'+ ' +1d'*17,'today +36600d -1d','today'+' '*257,
])
def test_invalid_or_excessive_expressions_are_rejected(expression):
    with pytest.raises(ValidationError):Parameter(source='relative',value=expression)


def test_relative_recipe_cannot_also_apply_legacy_day_offset():
    with pytest.raises(ValidationError):Parameter(source='relative',value='today',offset_days=1)
    assert Parameter(source='literal',value='today -10d').value=='today -10d'


def test_invalid_recipe_is_rejected_before_query_submission(client):
    response=client.post('/api/connectors/query/test',json={'connection':'db','sql':'SELECT * FROM main.facts','parameters':{'dt':{'source':'relative','value':'toady -10d'}}})
    assert response.status_code==422
    assert 'Use today or now' in response.text


def test_refresh_recalculates_the_stored_relative_recipe(source,monkeypatch):
    import sqlite3
    from app import managed_sources,polars_engine
    from app.features.connections.query import execution
    with sqlite3.connect(source) as connection:
        connection.execute('ALTER TABLE facts ADD COLUMN dt TEXT')
        connection.execute("UPDATE facts SET dt=CASE id WHEN 1 THEN '20261025' ELSE '20261026' END")
    clock=[datetime(2026,11,4,tzinfo=timezone.utc)]
    monkeypatch.setattr(execution,'resolve',lambda spec:resolve(spec,clock[0]))
    state=managed_sources.create(managed_sources.Create(connection='source',name='Relative daily query',sql='SELECT * FROM main.facts WHERE dt=:dt',parameters={'dt':{'source':'relative','value':'today -10d','format':'compact_date'}},timezone='UTC',refresh_interval_seconds=60))
    assert refresh(state['id'])['status']=='succeeded'
    first=managed_sources.detail(state['id'])['current_version_id']
    assert polars_engine.source(first).collect()['id'].to_list()==[1]
    clock[0]=datetime(2026,11,5,tzinfo=timezone.utc)
    assert refresh(state['id'])['status']=='succeeded'
    current=managed_sources.detail(state['id'])
    assert current['current_version_id']!=first
    assert polars_engine.source(current['current_version_id']).collect()['id'].to_list()==[2]
    assert current['parameters']['dt']['value']=='today -10d'
