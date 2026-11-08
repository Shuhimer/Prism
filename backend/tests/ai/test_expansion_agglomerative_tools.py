"""C08 actual sampled hierarchy jobs retain cohort seed and aggregate privacy."""
import copy
import json
import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool


def complete(client, identifier):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        if job['status'] == 'succeeded':return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('Bounded hierarchy job did not finish')


def cohort_mean(result, feature):
    sizes = next(table['rows'] for table in result['tables'] if table['title'] == 'Cluster sizes')
    means = next(table['rows'] for table in result['tables'] if table['title'] == 'Cluster means')
    counts = {row['cluster']: row['count'] for row in sizes}
    return sum(row['mean'] * counts[row['cluster']] for row in means if row['feature'] == feature) / result['used_rows']


def test_actual_agglomerative_provider_seed_repeatability_and_bounded_aggregates(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'agglo-tools.sqlite3')
    frame = pd.DataFrame(np.random.default_rng(42).normal(size=(2301, 10)), columns=[f'x{i}' for i in range(10)])
    frame.loc[2300] = np.nan
    with TestClient(app) as client:
        dataset = storage.save('hierarchical source', frame)['id']
        config = {'method': 'agglomerative_clustering', 'features': list(frame.columns),
                  'hyperparameters': {'agglomerative_clusters': 3, 'agglomerative_linkage': 'ward',
                      'agglomerative_metric': 'euclidean', 'seed': 7}}
        captured = {}
        def provider(messages, tools, deadline):
            receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
            if not receipts:return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
            captured['job'] = receipts[-1]['id']
            return {'content': 'Submitted the explicit hierarchy settings.'}
        monkeypatch.setattr(agent, 'provider', provider)
        agent.chat(request(dataset))
        original = complete(client, captured['job'])
        base = original['result']['analysis']
        assert base['used_rows'] == 2000 and base['source_rows'] == 2301
        assert base['automatic_selection']['eligible_rows'] == 2300
        assert base['automatic_selection']['seed'] == 7
        reruns = []
        for seed in (7, 19):
            submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
                **config, 'hyperparameters': {**config['hyperparameters'], 'seed': seed}})
            assert submitted.status_code == 202, submitted.text
            reruns.append(complete(client, submitted.json()['id'])['result']['analysis'])
        assert cohort_mean(base, 'x0') == pytest.approx(cohort_mean(reruns[0], 'x0'), abs=1e-12)
        assert not np.isclose(cohort_mean(base, 'x0'), cohort_mean(reruns[1], 'x0'), rtol=0, atol=1e-8)
        assert reruns[1]['automatic_selection']['seed'] == 19
        expected = copy.deepcopy(base['agglomerative_model'])
        base['agglomerative_model']['leaf_ids'] = ['private leaves']
        base['agglomerative_model']['assignments'] = ['private leaves']
        base['agglomerative_model']['resource_budget']['private_sql'] = 'private leaves'
        for table in base['tables']:
            table['columns'].append('raw_leaf')
            if table['rows']:table['rows'][0]['raw_leaf'] = 'private leaves'
        monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: original)
        def read_provider(messages, tools, deadline):
            receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
            if not receipts:return {'tool_calls': [tool('get_analysis_result', {'job_id': original['id']}, 'read')]}
            captured['summary'] = receipts[-1]
            return {'content': 'Read bounded cluster and anonymous merge aggregates.'}
        monkeypatch.setattr(agent, 'provider', read_provider)
        agent.chat(request(dataset))
        summary = captured['summary']
        assert summary['agglomerative_model'] == expected
        assert {table['title'] for table in summary['tables']} == {'Cluster sizes', 'Cluster means', 'Merge profile'}
        assert all(len(table['rows']) <= 40 for table in summary['tables'])
        assert summary['hierarchy_summary']['observation_assignments_included'] is False
        assert 'private leaves' not in json.dumps(summary) and 'plot' not in summary


def test_agglomerative_preflight_exact_budget_and_unsupported_paths(tmp_path, monkeypatch):
    from sklearn.cluster import AgglomerativeClustering
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'agglo-guards.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('bounded hierarchy guard', pd.DataFrame({'x': np.arange(2100, dtype=float)}))['id']
        config = {'method': 'agglomerative_clustering', 'features': ['x']}
        def no_fit(*args, **kwargs):pytest.fail('Validation and invalid settings must not fit')
        monkeypatch.setattr(AgglomerativeClustering, 'fit', no_fit)
        checked = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config)
        assert checked.status_code == 200 and checked.json()['valid'], checked.text
        exact = client.post(f'/api/datasets/{dataset}/analysis', json={**config, 'execution_mode': 'exact'})
        assert exact.status_code == 422, exact.text
        for override in ({'persist_model': True}, {'tuning': {'enabled': True}},
                         {'scenario_run_id': 'do-not-look-up', 'scenario': {'values': {'x': 0}}},
                         {'hyperparameters': {'agglomerative_linkage': 'ward', 'agglomerative_metric': 'manhattan'}}):
            invalid = client.post(f'/api/datasets/{dataset}/analysis', json={**config, **override})
            assert invalid.status_code == 422, invalid.text


def test_actual_twenty_cluster_twenty_feature_profile_provider_fits_wire(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'agglo-matrix.sqlite3')
    with TestClient(app) as client:
        columns = [f'feature{i}' for i in range(20)]
        dataset = storage.save('complete aggregate matrix', pd.DataFrame(
            np.random.default_rng(4).normal(size=(100, 20)), columns=columns))['id']
        submitted = client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'agglomerative_clustering', 'features': columns,
            'hyperparameters': {'agglomerative_clusters': 20}})
        assert submitted.status_code == 202, submitted.text
        job = complete(client, submitted.json()['id'])
        captured = {}
        def provider(messages, tools, deadline):
            receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
            if not receipts:return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'read')]}
            captured['summary'] = receipts[-1]
            return {'content': 'Read all cluster means without observation assignments.'}
        monkeypatch.setattr(agent, 'provider', provider)
        agent.chat(request(dataset))
        summary = captured['summary']
        assert summary.get('error') is None and len(json.dumps(summary, ensure_ascii=False)) < 64000
        profiles = summary['cluster_profiles']
        assert profiles['features'] == columns and len(profiles['clusters']) == 20
        assert all(len(cluster['means']) == 20 for cluster in profiles['clusters'])
        assert profiles['missing_mean_cells'] == 0 and sum(cluster['count'] for cluster in profiles['clusters']) == 100
        means = next(table for table in summary['tables'] if table['title'] == 'Cluster means')
        assert len(means['rows']) == 40 and len({row['cluster'] for row in means['rows']}) == 20
        assert any(table['omitted_rows'] == 360 for table in summary['hierarchy_summary']['tables'])
