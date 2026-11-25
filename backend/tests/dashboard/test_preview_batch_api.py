"""Public builder transport and durable worker use the same bounded preview contract."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app
from app.cluster import operations, repository, scheduling
from app.features.datasets import api as routes


@pytest.fixture
def fixture(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    return storage.save('preview channels', pd.DataFrame({'x': range(12), 'a': range(12,24), 'b': range(24,36)}))['id']


def test_batch_reads_match_single_chart_and_isolate_invalid_y(fixture):
    configs = [{'kind':'scatter', 'x':'x','y':y} for y in ('a','b','absent')]
    with TestClient(app) as client:
        base = f'/api/datasets/{fixture}/chart'
        batch = client.post(base+'-previews', json={'charts':configs})
        assert batch.status_code == 200, batch.text
        results = batch.json()['results']
        for config, entry in zip(configs[:2], results[:2]):
            full = client.post(base, json=config).json()
            preview = entry['value']
            assert preview['data'] == full['data']
            assert 'selections' not in preview and full['selections']
            assert preview['basis']['conditions_token'] == full['basis']['conditions_token']
            assert preview['provenance'] == full['provenance']
        assert results[2].get('error')
        assert client.post(base+'-previews', json={'charts':configs*2}).status_code == 422


def test_cluster_submission_runs_as_single_interactive_job(fixture,monkeypatch):
    payload = {}
    def submit(kind, data, key):
        payload.update(data)
        assert repository.queue(kind) == 'prism.interactive' and scheduling.lane(kind) == 'interactive'
        return {'id':'queued'}
    monkeypatch.setattr(routes,'enabled',lambda:True)
    monkeypatch.setattr(routes,'enqueue',submit)
    with TestClient(app) as client:
        route=f'/api/datasets/{fixture}/chart-previews'
        response=client.post(route,json={'charts':[{'kind':'scatter','x':'x','y':y} for y in ('a','b')]})
        assert response.json() == {'id':'queued'}
    result=operations.execute('chart_previews',payload)['value']
    assert len(result['results'])==2 and all(len(item['value']['data'])==12 for item in result['results'])
