"""Persisted runs and heterogeneous dashboard references across API processes."""
import time
from uuid import uuid4
import pytest


def completed(client, response):
    assert response.status_code == 202, response.text
    identifier = response.json()['id']
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        current = client.get('/api/jobs/' + identifier)
        assert current.status_code == 200, current.text
        job = current.json()
        if job['status'] == 'succeeded':
            return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.15)
    pytest.fail('Analysis integration job exceeded its deadline')


def test_analysis_runs_restore_and_dashboard_reference_validation(cluster):
    workspace = 'runs-' + uuid4().hex
    with cluster['client'](workspace) as first, cluster['client'](workspace, 18081) as second, cluster['client']('other-' + workspace) as outsider:
        demo = completed(second, first.post('/api/demo'))
        dataset_id = demo['result']['dataset_id']
        job = completed(second, first.post(f'/api/datasets/{dataset_id}/analysis', json={'method': 'kmeans', 'features': ['revenue', 'cost'], 'k': 3}))
        run_id = job['id']
        restored_response = second.get('/api/analysis-runs/' + run_id)
        assert restored_response.status_code == 200, restored_response.text
        restored = restored_response.json()
        assert restored['id'] == run_id
        assert restored['created_at']
        assert restored['result'] == job['result']['analysis']
        result = restored['result']
        assert result['dataset_id'] == dataset_id
        assert result['parameters']['features'] == ['revenue', 'cost']
        assert result['parameters']['k'] == 3
        assert result['plot'] and result['tables'] and result['metrics']
        provenance = result['provenance']
        assert provenance['schema_version'] == 1 and provenance['snapshot'] is True
        assert provenance['seed'] == 42
        assert len(provenance['definition_sha256']) == 64
        assert {'duckdb', 'numpy', 'scikit-learn'} <= provenance['versions'].keys()
        history = second.get('/api/analysis-runs', params={'dataset_id': dataset_id, 'limit': 1}).json()
        assert len(history) == 1 and history[0]['id'] == run_id
        assert history[0]['dataset_id'] == dataset_id and history[0]['method'] == 'kmeans'
        assert history[0]['parameters'] == result['parameters']
        assert second.get('/api/analysis-runs', params={'dataset_id': dataset_id, 'limit': 1, 'offset': 1}).json() == []
        assert second.get('/api/analysis-runs', params={'dataset_id': uuid4().hex}).json() == []
        assert outsider.get('/api/analysis-runs/' + run_id).status_code == 404
        assert outsider.get('/api/analysis-runs').json() == []
        assert first.get('/api/analysis-runs/' + demo['id']).status_code == 404
        widgets = [
            {'id': uuid4().hex, 'kind': 'analysis', 'datasetId': dataset_id, 'runId': run_id,
             'view': view, 'tableIndex': 0, 'wide': view != 'summary',
             'config': {'kind': 'scatter', 'title': '저장된 군집 분석', 'x': 'revenue', 'y': 'cost'}}
            for view in ('summary', 'plot', 'table')
        ]
        # A pre-upgrade chart has no widget kind; it must remain valid beside runs.
        widgets.append({'id': uuid4().hex, 'datasetId': dataset_id, 'config': {'kind': 'bar', 'x': 'category', 'y': 'revenue'}, 'wide': False})
        board_id = uuid4().hex
        path = '/api/dashboards/' + board_id
        saved = first.put(path, json={'name': '분석과 차트', 'widgets': widgets})
        assert saved.status_code == 200, saved.text
        board = second.get(path).json()
        assert board['widgets'] == widgets
        assert board['role'] == 'owner'
        assert any(b['id'] == board_id and b['widgets'] == widgets for b in second.get('/api/dashboards').json())
        for change in ({'datasetId': uuid4().hex}, {'tableIndex': 999, 'view': 'table'}, {'view': 'invalid'}, {'runId': demo['id']}):
            invalid = [{**widgets[0], **change}]
            rejected = first.put(path, json={'name': '잘못된 참조', 'widgets': invalid, 'revision': board['revision']})
            assert rejected.status_code in {404, 422}, rejected.text
        # Invalid edits leave the saved board and revision untouched.
        assert second.get(path).json() == board
        # Saved snapshots restore without starting another analysis job.
        assert first.get('/api/analysis-runs', params={'dataset_id': dataset_id}).json() == history
