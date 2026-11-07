"""Real PostgreSQL/S3 publication of a retention-only empty managed version."""
import sqlite3
from datetime import datetime,timezone
from app import managed_sources as managed,storage
from app.cluster.context import scope
from app.features.datasets import incremental_retention as retention
from ..support.cluster_managed import managed_database,complete


def test_empty_retention_snapshot_is_published_without_rewinding_cursor(managed_database,monkeypatch):
    with sqlite3.connect(managed_database) as connection:
        connection.execute('ALTER TABLE facts ADD COLUMN seen TEXT')
        connection.execute("UPDATE facts SET seen='2026-11-06T12:00:00'")
    monkeypatch.setattr(retention,'utc_now',lambda:datetime(2026,11,7,tzinfo=timezone.utc))
    with scope('owner','team'):
        source=managed.create(managed.Create(connection='source',table='main.facts',name='Cluster retention',incremental={'key':'id','watermark':'id','append_only_confirmed':True,'retention':{'max_age_days':2,'time_column':'seen'}}))
        assert complete(source['id'])['status']=='succeeded'
        before=managed.detail(source['id'])
        monkeypatch.setattr(retention,'utc_now',lambda:datetime(2026,11,10,tzinfo=timezone.utc))
        assert complete(source['id'])['status']=='succeeded'
        after=managed.detail(source['id'])
        assert after['current_version_id']!=before['current_version_id']
        assert after['incremental_state']['cursor']==before['incremental_state']['cursor']
        assert storage.get(source['id'])['rows']==0
        assert after['history'][0]['incremental_refresh']['removed_rows']==2
