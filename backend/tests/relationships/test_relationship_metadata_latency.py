"""Relationship chart/query metadata is read once per source and request."""

import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import execution, storage
from app.main import app
from app.features.relationships.schemas import Graph, Key, Relationship
from app.features.relationships.service import save


client = TestClient(app)


@pytest.fixture
def related_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'relationship-latency.sqlite')
    customers = storage.save('customers', pd.DataFrame({
        'customer_id': [1, 2, 3], 'region': ['East', 'West', 'East'],
    }))
    orders = storage.save('orders', pd.DataFrame({
        'client_key': [1, 1, 2, 3], 'amount': [10, 20, 30, 40],
    }))
    edge = Relationship(id='customers-orders', source=customers['id'], target=orders['id'],
                        keys=[Key(source='customer_id', target='client_key')], direction='both')
    graph = save(Graph(revision=0, relationships=[edge]))
    return customers['id'], orders['id'], graph.revision


def _count_reads(monkeypatch):
    original = storage.get
    reads = []

    def counted(identifier):
        reads.append(identifier)
        return original(identifier)

    monkeypatch.setattr(storage, 'get', counted)
    return reads


def _query(target, source, revision):
    return client.post(f'/api/datasets/{target}/query', json={
        'relationship_revision': revision,
        'related_filters': [{'dataset_id': source, 'filters': [
            {'column': 'region', 'operator': 'in', 'values': ['East']},
        ]}],
    })


def _chart(target, source, revision):
    return client.post(f'/api/datasets/{target}/chart', json={
        'kind': 'bar', 'x': 'client_key', 'y': 'amount', 'aggregation': 'sum',
        'relationship_revision': revision,
        'related_filters': [{'dataset_id': source, 'filters': [
            {'column': 'region', 'operator': 'in', 'values': ['East']},
        ]}],
    })


@pytest.mark.parametrize('backend', ['polars', 'duckdb'])
@pytest.mark.parametrize('legacy_profile', [False, True])
def test_relationship_chart_and_query_read_each_source_once(
        related_sources, monkeypatch, backend, legacy_profile):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', backend)
    customer_id, order_id, revision = related_sources
    if legacy_profile:
        # Keep schema and row counts while removing stats that legacy profiles lack.
        for identifier in (customer_id, order_id):
            with storage.connect() as conn:
                row = conn.execute('SELECT profile_json FROM datasets WHERE id=?', (identifier,)).fetchone()
                profile = json.loads(row[0])
                profile.pop('statistics_version', None)
                profile.pop('summary', None)
                conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',
                             (json.dumps(profile), identifier))

        def forbidden(*args, **kwargs):
            pytest.fail('Relationship reads should use the persisted schema without rebuilding statistics')

        monkeypatch.setattr(execution, 'profile', forbidden)

    reads = _count_reads(monkeypatch)
    queried = _query(order_id, customer_id, revision)
    assert queried.status_code == 200, queried.text
    assert queried.json()['total_rows'] == 3
    assert sum(row['amount'] for row in queried.json()['rows']) == 70
    assert sorted(reads) == sorted([customer_id, order_id])

    reads.clear()
    charted = _chart(order_id, customer_id, revision)
    assert charted.status_code == 200, charted.text
    assert charted.json()['source_rows'] == 3
    assert sum(point['value'] for point in charted.json()['data']) == 70
    assert sorted(reads) == sorted([customer_id, order_id])


def test_stale_relationship_revision_remains_conflict(related_sources):
    customer_id, order_id, revision = related_sources
    stale = _query(order_id, customer_id, revision - 1)
    assert stale.status_code == 409
