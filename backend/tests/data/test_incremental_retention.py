"""Published snapshot windows, retention-only changes and cursor preservation."""
import sqlite3
from datetime import datetime,timezone
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import managed_sources as managed,execution,storage
from app.query_models import TableQuery
from app.features.datasets.incremental import Incremental
from app.features.datasets import incremental_retention as retention
from ..support.managed_sources import source,refresh
from ..support.database_files import client

@pytest.fixture
def origin(source,monkeypatch):
    with sqlite3.connect(source) as connection:
        connection.execute('ALTER TABLE facts ADD COLUMN watermark INTEGER')
        connection.execute('ALTER TABLE facts ADD COLUMN event_time TEXT')
        connection.execute("UPDATE facts SET watermark=id*10,event_time=CASE id WHEN 1 THEN '2026-11-04T12:00:00' ELSE '2026-11-06T12:00:00' END")
    monkeypatch.setattr(retention,'utc_now',lambda:datetime(2026,11,7,tzinfo=timezone.utc))
    return source

def create(policy,zone='UTC'):
    return managed.create(managed.Create(connection='source',name='Bounded append',sql='SELECT * FROM main.facts',timezone=zone,incremental={'key':'id','watermark':'watermark','overlap':2,'append_only_confirmed':True,'retention':policy}))['id']

def ids(identifier):return sorted(row['id'] for row in execution.query(identifier,TableQuery())['rows'])

def append(path,identifier,watermark,time='2026-11-07T00:00:00'):
    with sqlite3.connect(path) as connection:connection.execute('INSERT INTO facts VALUES (?,?,?,?,?)',(identifier,'new',1.,watermark,time))


def test_maximum_rows_ties_full_reconciliation_and_noop(origin):
    identifier=create({'max_rows':3});assert refresh(identifier)['status']=='succeeded'
    first=managed.detail(identifier)['current_version_id']
    for index in [3,4,5]:append(origin,index,index*10)
    assert refresh(identifier)['status']=='succeeded'
    current=managed.detail(identifier)
    assert ids(identifier)==[3,4,5] and ids(first)==[1,2]
    assert current['history'][0]['incremental_refresh']['removed_rows']==2
    version=current['current_version_id']
    assert refresh(identifier)['status']=='succeeded' and managed.detail(identifier)['current_version_id']==version
    # A full source scan must not reintroduce intentionally pruned history.
    with managed.connection() as connection:
        state=managed.read(connection,identifier);state['incremental_state']['refreshes_since_full']=24;managed.write(connection,state)
    assert refresh(identifier)['status']=='succeeded' and managed.detail(identifier)['current_version_id']==version
    append(origin,6,50)
    assert refresh(identifier)['status']=='succeeded' and ids(identifier)==[4,5,6]
    assert managed.detail(identifier)['incremental_state']['cursor']=={'watermark':'50','key':'6'}


def test_period_ages_out_without_new_rows_and_can_publish_empty(origin,monkeypatch):
    identifier=create({'max_age_days':2,'time_column':'event_time'})
    assert refresh(identifier)['status']=='succeeded' and ids(identifier)==[2]
    before=managed.detail(identifier)
    monkeypatch.setattr(retention,'utc_now',lambda:datetime(2026,11,10,tzinfo=timezone.utc))
    assert refresh(identifier)['status']=='succeeded' and ids(identifier)==[]
    after=managed.detail(identifier)
    assert after['current_version_id']!=before['current_version_id']
    assert after['incremental_state']['cursor']==before['incremental_state']['cursor']
    assert after['history'][0]['incremental_refresh']['removed_rows']==1
    empty_version=after['current_version_id']
    assert refresh(identifier)['status']=='succeeded' and managed.detail(identifier)['current_version_id']==empty_version
    append(origin,3,30,'2026-11-10T00:00:00')
    assert refresh(identifier)['status']=='succeeded' and ids(identifier)==[3]


def test_both_limits_apply_with_source_timezone_and_offset_text(origin,monkeypatch):
    monkeypatch.setattr(retention,'utc_now',lambda:datetime(2026,11,7,0,30,tzinfo=timezone.utc))
    with sqlite3.connect(origin) as connection:
        connection.execute("UPDATE facts SET event_time=CASE id WHEN 1 THEN '2026-11-06 04:00:00' ELSE '2026-11-06T04:00:00+00:00' END")
    identifier=create({'max_rows':2,'max_age_days':1,'time_column':'event_time'},zone='Asia/Seoul')
    assert refresh(identifier)['status']=='succeeded' and ids(identifier)==[2]
    append(origin,3,30,'20261107010000');append(origin,4,40,'2026-11-07T01:00:00+09:00')
    assert refresh(identifier)['status']=='succeeded' and ids(identifier)==[3,4]

@pytest.mark.parametrize('bad',[None,'not a date'])
def test_invalid_time_preserves_previous_version_and_cursor(origin,bad):
    identifier=create({'max_age_days':2,'time_column':'event_time'})
    assert refresh(identifier)['status']=='succeeded';before=managed.detail(identifier)
    append(origin,3,30,bad)
    assert refresh(identifier)['status']=='failed'
    after=managed.detail(identifier)
    assert after['current_version_id']==before['current_version_id'] and after['incremental_state']==before['incremental_state']


def test_retention_applies_before_the_accumulated_row_cap(origin,monkeypatch):
    monkeypatch.setenv('PRISM_CONNECTOR_MAX_ROWS','3')
    identifier=create({'max_rows':3});assert refresh(identifier)['status']=='succeeded'
    for i in [3,4]:
        append(origin,i,i*10);assert refresh(identifier)['status']=='succeeded'
    assert ids(identifier)==[2,3,4]

@pytest.mark.parametrize('policy',[{}, {'max_rows':0},{'max_age_days':0,'time_column':'event_time'},{'max_age_days':2},{'max_rows':10,'time_column':'event_time'}])
def test_invalid_retention_configuration(policy):
    with pytest.raises(ValidationError):Incremental(key='id',watermark='watermark',append_only_confirmed=True,retention=policy)


def test_numeric_period_column_is_rejected_at_registration(origin):
    with pytest.raises(HTTPException):create({'max_age_days':2,'time_column':'watermark'})


def test_default_upload_still_rejects_empty_files(client):
    response=client.post('/api/datasets?allow_empty=true',files={'file':('empty.csv',b'id,value\n')})
    assert response.status_code==422


def test_typed_utc_timestamp_does_not_get_reinterpreted_in_source_zone(monkeypatch):
    from app import engine
    from app.features.datasets.incremental import Incremental
    monkeypatch.setattr(retention,'utc_now',lambda:datetime(2026,11,7,tzinfo=timezone.utc))
    config=Incremental(key='id',watermark='watermark',append_only_confirmed=True,retention={'max_age_days':1,'time_column':'seen'})
    source="SELECT 1 AS id,2 AS watermark,TIMESTAMPTZ '2026-11-06 00:30:00+00' AS seen"
    with engine.session() as connection:
        retained,_=retention.apply(connection,source,config,'"id"','"watermark"','Asia/Seoul')
        assert connection.execute(f'SELECT COUNT(*) FROM ({retained})').fetchone()[0]==1
