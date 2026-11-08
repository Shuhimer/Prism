"""C10 actual density-provider jobs expose aggregates, never assignments/trees."""
import copy
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool
from ..support.analysis_jobs import complete


def test_actual_density_provider_cohort_seed_and_aggregate_privacy(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'density-tools.sqlite3')
    frame = pd.DataFrame(np.random.default_rng(11).normal(size=(2101, 10)), columns=[f'x{i}' for i in range(10)])
    frame.loc[2100] = None
    config = {'method': 'hdbscan', 'features': list(frame.columns),
              'hyperparameters': {'hdbscan_min_cluster_size': 5, 'hdbscan_min_samples': 3,
                   'hdbscan_selection_method': 'eom', 'hdbscan_selection_epsilon': .01, 'seed': 7}}
    with TestClient(app) as client:
        dataset = storage.save('density source', frame)['id']
        captured = {}
        def submit(messages, tools, deadline):
            receipts = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
            if not receipts:return {'tool_calls': [tool('analysis_catalog', {}, 'catalog'),
                tool('validate_analysis', {'dataset_id': dataset, 'config': config}, 'check'),
                tool('validate_analysis', {'dataset_id': dataset, 'config': {**config, 'hyperparameters': {
                    **config['hyperparameters'], 'hdbscan_selection_method': 'leaf'}}}, 'unsupported'),
                tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
            captured.update(receipts)
            return {'content': 'Submitted the standardized density cohort.'}
        monkeypatch.setattr(agent, 'provider', submit)
        agent.chat(request(dataset))
        assert captured['check']['valid'] and 'hdbscan' in json.dumps(captured['catalog'])
        assert captured['unsupported']['valid'] is False
        assert 'leaf' in ' '.join(captured['unsupported']['errors']).lower()
        job = complete(client, captured['run']['id'])
        source = job['result']['analysis']
        assert source['source_rows'] == 2101 and source['used_rows'] == 2000
        assert source['automatic_selection']['eligible_rows'] == 2100 and source['automatic_selection']['seed'] == 7
        reruns = [complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            **config, 'hyperparameters': {**config['hyperparameters'], 'seed': seed}}))['result']['analysis'] for seed in (7, 19)]
        assert source['plot'] == reruns[0]['plot'] and source['plot'] != reruns[1]['plot']
        expected = copy.deepcopy(source['density_model'])
        source['density_model']['labels'] = ['private assignments']
        source['density_model']['tree'] = ['private assignments']
        source['density_model']['resource_budget']['sql'] = 'private assignments'
        for table in source['tables']:
            table['columns'].append('raw_strength')
            if table['rows']:table['rows'][0]['raw_strength'] = 'private assignments'
        monkeypatch.setattr(agent.jobs, 'get', lambda *args: job)
        def read(messages, tools, deadline):
            receipts = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not receipts:return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'read')]}
            captured['summary'] = receipts[-1]
            return {'content': 'Read noise and bounded density-cluster aggregates.'}
        monkeypatch.setattr(agent, 'provider', read)
        agent.chat(request(dataset))
        summary = captured['summary']
        assert summary.get('error') is None and summary['density_model'] == expected
        assert {table['title'] for table in summary['tables']} == {'Density clusters', 'Noise summary'}
        assert summary['cluster_profiles']['observation_assignments_included'] is False
        assert summary['cluster_profiles']['membership_vectors_included'] is False
        assert 'private assignments' not in json.dumps(summary) and 'plot' not in summary


def test_density_many_cluster_complete_profiles_fit_provider_wire(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'density-many.sqlite3')
    centers = np.repeat(np.arange(60, dtype=float) * 10, 5)
    rng = np.random.default_rng(3)
    frame = pd.DataFrame({f'feature{i}': centers + rng.normal(0, .00001, len(centers)) for i in range(20)})
    with TestClient(app) as client:
        dataset = storage.save('many compact density groups', frame)['id']
        job = complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json={
            'method': 'hdbscan', 'features': list(frame.columns), 'hyperparameters': {
                'hdbscan_min_cluster_size': 3, 'hdbscan_min_samples': 2, 'hdbscan_selection_method': 'leaf'}}))
        model = job['result']['analysis']['density_model']
        assert model['cluster_count'] > 50 and model['profiled_clusters'] == 50
        assert model['omitted_clusters'] == model['cluster_count'] - 50
        assert model['profiled_members'] + model['omitted_clustered_members'] + model['noise_count'] == 300
        captured = {}
        def provider(messages, tools, deadline):
            receipts = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not receipts:return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'read')]}
            captured['summary'] = receipts[-1]
            return {'content': 'Read all profiled density means with explicit omissions.'}
        monkeypatch.setattr(agent, 'provider', provider)
        agent.chat(request(dataset))
        summary = captured['summary']
        assert summary.get('error') is None and len(json.dumps(summary, ensure_ascii=False)) < 64000
        profiles = summary['cluster_profiles']
        assert profiles['features'] == list(frame.columns) and len(profiles['clusters']) == 50
        assert all(len(cluster['means']) == 20 for cluster in profiles['clusters'])
        assert profiles['missing_mean_cells'] == 0


def test_density_preflight_no_fit_exact_unsupported_and_min_samples(tmp_path, monkeypatch):
    from sklearn.cluster import HDBSCAN
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'density-guard.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('density validation source', pd.DataFrame({'x': np.arange(2100, dtype=float)}))['id']
        config = {'method': 'hdbscan', 'features': ['x']}
        def no_fit(*args, **kwargs):pytest.fail('Preflight and invalid settings must not fit HDBSCAN')
        monkeypatch.setattr(HDBSCAN, 'fit', no_fit)
        checked = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config)
        assert checked.status_code == 200 and checked.json()['valid'], checked.text
        exact = client.post(f'/api/datasets/{dataset}/analysis', json={**config, 'execution_mode': 'exact'})
        assert exact.status_code == 422, exact.text
        for override in ({'persist_model': True}, {'tuning': {'enabled': True}}, {'execution_mode': 'latest'},
            {'scenario_run_id': 'never-look-up', 'scenario': {'values': {'x': 1}}}):
            rejected = client.post(f'/api/datasets/{dataset}/analysis', json={**config, **override})
            assert rejected.status_code == 422, rejected.text
        small = storage.save('small', pd.DataFrame({'x': [0., 1., 2.]}))['id']
        invalid = client.post(f'/api/datasets/{small}/analysis/validate', json={**config,
            'hyperparameters': {'hdbscan_min_cluster_size': 2, 'hdbscan_min_samples': 10}})
        assert invalid.status_code == 200 and not invalid.json()['valid'], invalid.text
