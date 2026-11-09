"""Actual workers/API sharing for the no-quota chart/analysis follow-up."""
import csv
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime, timedelta, timezone
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from ..support.sharing_scenarios import wait


def observations():
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(['time', 'x', 'y', 'z', 'binary', 'nullable_a', 'nullable_b', 'private_note'])
    origin = datetime(2026, 11, 8, tzinfo=timezone.utc)
    for i in range(320):
        x = i / 10 + math.sin(i / 9)
        z = math.sin(i / 7) + math.cos(i / 4)
        writer.writerow([(origin + timedelta(seconds=i)).isoformat(), x,
                         .9 * x + .2 * math.cos(i / 5), z,
                         'positive' if i % 5 < 2 else 'negative',
                         '' if i % 4 < 2 else 'present', '' if i % 2 == 0 else 'present',
                         'private-followup-note'])
    return stream.getvalue().encode()


def test_followup_selected_diagnostics_across_real_service_boundaries(cluster):
    workspace, recipient = 'followup-' + uuid4().hex, 'reader-' + uuid4().hex
    with cluster['client'](workspace) as owner, cluster['client'](workspace, 18081) as other, \
            cluster['client'](recipient, 18081) as guest:
        guest.headers['Authorization'] = 'Bearer ' + cluster['token'](recipient, 'followup-reader')
        uploaded = wait(other, owner.post('/api/datasets', files={
            'file': ('followup.csv', observations())}))
        dataset = uploaded['result']['dataset_id']
        charts = {
            'missing-patterns': {'kind': 'missingness', 'dimensions': ['nullable_a', 'nullable_b']},
            'missing-pairs': {'kind': 'missingness', 'dimensions': ['nullable_a', 'nullable_b'],
                              'missingness_view': 'co_missing'},
            'pacf': {'kind': 'pacf', 'x': 'time', 'y': 'z', 'pacf_lags': 12,
                     'series_window_rows': 256},
        }
        for config in charts.values():
            value = wait(other, owner.post(f'/api/datasets/{dataset}/chart', json=config))['result']['value']
            assert value['source_rows'] == 320
            assert value['data'] and value['selections'] == []
        requests = {
            'classifier': {'method': 'logistic_classification', 'features': ['x', 'z'], 'target': 'binary'},
            'regressor': {'method': 'regression', 'features': ['x', 'z'], 'target': 'y', 'execution_mode': 'exact'},
            'one': {'method': 'onesample_t', 'features': ['x'], 'null_mean': 10, 'confidence_level': .9},
            'paired': {'method': 'paired_t', 'features': ['x', 'y'], 'confidence_level': .9},
            'welch': {'method': 'ttest', 'features': ['x'], 'group': 'binary', 'confidence_level': .9},
            'hotelling': {'method': 'hotelling', 'features': ['x', 'z'],
                          'null_mean_by_feature': {'x': 10, 'z': 0}},
        }
        jobs, results = {}, {}
        for name, config in requests.items():
            job = wait(other, owner.post(f'/api/datasets/{dataset}/analysis', json={
                **config, 'observation_unit': 'independent', 'hyperparameters': {'test_size': .25, 'seed': 7}}))
            jobs[name], results[name] = job, job['result']['analysis']
        for name in ['one', 'paired', 'welch']:
            assert results[name]['parameters']['confidence_level'] == .9
        families = {'classifier': ['reliability', 'precision_recall', 'roc'],
                    'regressor': ['residual_vs_fitted', 'residual_distribution', 'residual_qq']}
        for name, keys in families.items():
            result = results[name]
            assert result['evaluation']['evaluation_kind'] == 'holdout'
            assert result['evaluation']['train_rows'] + result['evaluation']['test_rows'] == 320
            for key in keys:
                component = result['diagnostics'][key]
                assert component['status'] == 'available', component
                assert component['plot'] and component['tables']
        widgets = [{'id': name, 'kind': 'chart', 'datasetId': dataset, 'config': config, 'placed': True}
                   for name, config in charts.items()]
        for name, keys in families.items():
            for key in keys:
                widgets.append({'id': key, 'kind': 'analysis', 'datasetId': dataset,
                                'runId': jobs[name]['id'], 'diagnosticKey': key, 'view': 'plot',
                                'placed': True, 'config': {'kind': 'scatter', 'title': key, 'x': 'x', 'y': 'y'}})
            for suffix, key, view in [('legacy', None, 'plot'), ('table', keys[0], 'table')]:
                widgets.append({'id': name + '-' + suffix, 'kind': 'analysis', 'datasetId': dataset,
                                'runId': jobs[name]['id'], 'view': view, 'tableIndex': 0,
                                **({'diagnosticKey': key} if key else {}), 'placed': True,
                                'config': {'kind': 'scatter', 'title': name, 'x': 'x', 'y': 'y'}})
        for name in ['one', 'paired', 'welch', 'hotelling']:
            widgets.append({'id': name, 'kind': 'analysis', 'datasetId': dataset, 'runId': jobs[name]['id'],
                            'view': 'summary' if name != 'hotelling' else 'table', 'tableIndex': 0,
                            'placed': True, 'config': {'kind': 'bar', 'title': name}})
        for i, widget in enumerate(widgets):
            widget['layout'] = {'x': 24 + i % 3 * 424, 'y': 24 + i // 3 * 324, 'w': 400, 'h': 300, 'z': i}
            widget['showTitle'] = True
            widget['config']['title'] = widget['id']
        assert len(widgets) == 17
        board = uuid4().hex
        saved = owner.put('/api/dashboards/' + board, json={'name': 'Follow-up acceptance', 'widgets': widgets})
        assert saved.status_code == 200, saved.text
        assert other.get('/api/dashboards/' + board).json()['widgets'] == widgets
        invited = owner.put('/api/dashboards/' + board + '/guests', json={
            'workspace': recipient, 'subject': 'followup-reader'})
        assert invited.status_code == 200, invited.text
        grant = invited.json()['guests'][0]['id']
        shared = '/api/shared-dashboards/' + grant
        for name in charts:
            value = wait(guest, guest.post(shared + f'/widgets/{name}/chart', json={}), shared=True)['result']['value']
            assert value['source_rows'] == 320
        for widget in widgets:
            if widget['kind'] != 'analysis':
                continue
            response = guest.get(shared + f'/widgets/{widget["id"]}/analysis')
            assert response.status_code == 200, response.text
            result = response.json()['result']
            assert not {'parameters', 'dataset_id', 'simulation', 'diagnostics'} & result.keys()
            payload = json.dumps(result)
            assert 'private-followup-note' not in payload and dataset not in payload and workspace not in payload
            if widget['view'] == 'plot':
                assert result['plot']
            if widget['view'] == 'table':
                assert result['tables']
        # Real dashboards issue these requests concurrently. Four pooled outer
        # grant transactions must not each wait for a second authorization slot.
        analysis_widgets=[widget for widget in widgets if widget['kind']=='analysis']
        parallel_ids=[analysis_widgets[i%len(analysis_widgets)]['id'] for i in range(17)]
        barrier=Barrier(len(parallel_ids))
        def parallel_read(widget_id):
            barrier.wait(timeout=10)
            return guest.get(shared+f'/widgets/{widget_id}/analysis')
        with ThreadPoolExecutor(max_workers=len(parallel_ids)) as executor:
            parallel_responses=list(executor.map(parallel_read,parallel_ids))
        assert all(response.status_code==200 for response in parallel_responses),[(response.status_code,response.text[:300]) for response in parallel_responses if response.status_code!=200]
        for response in parallel_responses:
            payload=json.dumps(response.json()['result'])
            assert 'private-followup-note' not in payload and dataset not in payload and workspace not in payload
        for job in jobs.values():
            assert guest.get('/api/analysis-runs/' + job['id']).status_code == 404
        assert guest.get('/api/datasets/' + dataset).status_code == 404
        invalid = {**widgets[3], 'diagnosticKey': 'not_a_recorded_diagnostic'}
        response = owner.put('/api/dashboards/' + uuid4().hex, json={'name': 'Invalid artifact', 'widgets': [invalid]})
        assert response.status_code == 422, response.text
        wrong_method = {**widgets[3], 'runId': jobs['regressor']['id'], 'diagnosticKey': 'reliability'}
        response = owner.put('/api/dashboards/' + uuid4().hex, json={'name': 'Wrong method', 'widgets': [wrong_method]})
        assert response.status_code == 422, response.text
        if os.environ.get('PRISM_FOLLOWUP_BROWSER') == '1':
            root = Path(__file__).resolve().parents[3]
            env = {**os.environ, 'PRISM_FOLLOWUP_BASE': 'http://127.0.0.1:18080',
                   'PRISM_FOLLOWUP_GRANT': grant,
                   'PRISM_FOLLOWUP_GUEST_TOKEN': guest.headers['Authorization'].removeprefix('Bearer '),
                   'PRISM_FOLLOWUP_ARTIFACTS': str(root / 'docs/validation/evidence/chart-analysis-followup/r04/ui/public')}
            subprocess.run([sys.executable, str(Path(__file__).with_name('browser_followup_diagnostics.py'))],
                           env=env, check=True, timeout=120)
        assert owner.delete('/api/dashboards/' + board + '/guests/' + grant).status_code == 200
        assert guest.get(shared).status_code == 404
        with ThreadPoolExecutor(max_workers=17) as executor:
            denied=list(executor.map(lambda widget_id:guest.get(shared+f'/widgets/{widget_id}/analysis'),parallel_ids))
        assert all(response.status_code==404 for response in denied)


def test_nested_metadata_scopes_keep_real_postgres_savepoint_atomicity(cluster):
    """Inner failures cannot commit the grant-owning outer transaction or leak it."""
    import pytest
    from app.cluster import db
    with db.connection() as outer:
        outer.execute('CREATE TEMP TABLE nested_metadata_regression(value INTEGER) ON COMMIT DROP')
        outer.execute('INSERT INTO nested_metadata_regression VALUES(1)')
        backend=outer.execute('SELECT pg_backend_pid() AS pid').fetchone()['pid']
        with pytest.raises(ValueError):
            with db.connection() as inner:
                assert inner is outer
                assert inner.execute('SELECT pg_backend_pid() AS pid').fetchone()['pid']==backend
                inner.execute('INSERT INTO nested_metadata_regression VALUES(2)')
                raise ValueError('rollback inner savepoint')
        assert outer.execute('SELECT array_agg(value) AS values FROM nested_metadata_regression').fetchone()['values']==[1]
        with db.connection() as nested:
            nested.execute('INSERT INTO nested_metadata_regression VALUES(3)')
        assert outer.execute('SELECT array_agg(value ORDER BY value) AS values FROM nested_metadata_regression').fetchone()['values']==[1,3]
    assert db._active_connection.get() is None
