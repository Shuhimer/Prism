"""C09 actual CI-only assistant families, numeric states and bounded privacy."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool
from ..support.analysis_jobs import complete


def test_actual_bootstrap_thirty_column_provider_family_detail_and_privacy(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'bootstrap-family.sqlite3')
    frame = pd.DataFrame(np.random.default_rng(11).normal(size=(400, 29)), columns=[f'feature{i}' for i in range(29)])
    frame['failed'] = [1.] + [None] * 399
    with TestClient(app) as client:
        dataset = storage.save('independent interval family', frame)['id']
        config = {'method': 'bootstrap_mean_ci', 'features': list(frame.columns),
                  'hyperparameters': {'bootstrap_resamples': 9999, 'bootstrap_method': 'percentile', 'seed': 7}}
        captured = {}
        def submit(messages, tools, deadline):
            receipts = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
            if not receipts:return {'tool_calls': [tool('analysis_catalog', {}, 'catalog'),
                tool('validate_analysis', {'dataset_id': dataset, 'config': config}, 'check'),
                tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
            captured.update(receipts)
            return {'content': 'Submitted independent pointwise mean intervals.'}
        monkeypatch.setattr(agent, 'provider', submit)
        agent.chat(request(dataset))
        assert 'bootstrap_mean_ci' in json.dumps(captured['catalog'])
        assert captured['run'].get('id'), captured
        job = complete(client, captured['run']['id'])
        source = job['result']['analysis']
        assert source['interval_family'] == {'requested_intervals': 30, 'successful_intervals': 29,
                                             'failed_intervals': 1, 'coverage': 'pointwise', 'simultaneous': False}
        child = source['column_results'][0]['result']['bootstrap_interval']
        assert child['selected_rows'] == 333 and child['resource_budget']['family_size'] == 30
        assert child['resampling_seed'] == 7 and child['cohort_sampling_seed'] == 42
        assert '"family_size": 30' in json.dumps(captured['check'])
        exact = client.post(f'/api/datasets/{dataset}/analysis', json={**config, 'execution_mode': 'exact'})
        assert exact.status_code == 422, exact.text
        child['replicates'] = ['private replacement draws']
        source['column_results'][0]['result']['metrics'][0]['private_raw'] = 'private replacement draws'
        child['resource_budget']['private_sql'] = 'private replacement draws'
        source['tables'][0]['columns'].append('raw_observation')
        source['tables'][0]['rows'][0]['raw_observation'] = 'private replacement draws'
        monkeypatch.setattr(agent.jobs, 'get', lambda *args: job)
        def read(messages, tools, deadline):
            receipts = {m['tool_call_id']: json.loads(m['content']) for m in messages if m['role'] == 'tool'}
            if not receipts:return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'overview')]}
            if 'detail' not in receipts:
                captured['overview'] = receipts['overview']
                return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id'], 'column_index': 0}, 'detail'),
                                      tool('get_analysis_result', {'job_id': job['id'], 'column_index': 29}, 'failure')]}
            captured.update(receipts)
            return {'content': 'Read all pointwise intervals and the failed-column explanation.'}
        monkeypatch.setattr(agent, 'provider', read)
        agent.chat(request(dataset))
        overview = captured['overview']
        assert overview.get('error') is None and len(json.dumps(overview, ensure_ascii=False)) < 64000
        assert len(overview['column_results']) == len(overview['tables'][0]['rows']) == 30
        assert overview['interval_family'] == source['interval_family']
        assert captured['detail']['bootstrap_interval']['resource_budget']['family_size'] == 30
        assert captured['detail']['interval_family'] == source['interval_family']
        assert captured['failure']['column_status'] == 'failed' and captured['failure']['error']
        assert captured['failure']['tables'] == [] and captured['failure']['interval_family'] == source['interval_family']
        for result in (overview, captured['detail']):
            wire = json.dumps(result)
            assert 'private replacement draws' not in wire and 'raw_observation' not in wire
            assert 'multiple_testing' not in result
            assert not any('p-value' in name or 'Holm' in name for table in result['tables'] for name in table['columns'])
            assert not any('p-value' in metric['label'] or 'Holm' in metric['label'] for metric in result['metrics'])
            assert 'plot' not in result


def test_bootstrap_seed_constant_basic_extreme_and_preflight_guards(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'bootstrap-guards.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('finite extreme observations', pd.DataFrame({
            'skew': [0., 0., 0., 0., 100.], 'constant': [7.] * 5,
            'extreme': [-1.7e308, 1.7e308, 1.7e308, 1.7e308, 1.7e308]}))['id']
        base = {'method': 'bootstrap_mean_ci', 'features': ['skew'], 'confidence_level': .95,
                'hyperparameters': {'bootstrap_resamples': 199, 'bootstrap_method': 'basic', 'seed': 7}}
        def run(config):return complete(client, client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config))['result']['analysis']
        first = run(base)['bootstrap_interval']
        repeated = run(base)['bootstrap_interval']
        assert first == repeated and first['lower'] < 0
        changed_seed = run({**base, 'hyperparameters': {**base['hyperparameters'], 'seed': 19}})['bootstrap_interval']
        assert changed_seed['resampling_seed'] == 19 and changed_seed['cohort_sampling_seed'] == 42
        assert changed_seed['estimate'] == first['estimate'] and changed_seed['selected_rows'] == first['selected_rows']
        constant = run({**base, 'features': ['constant']})['bootstrap_interval']
        assert constant['constant'] and constant['estimate'] == constant['lower'] == constant['upper'] == 7
        extreme = run({**base, 'features': ['extreme']})['bootstrap_interval']
        assert all(extreme[key] in {'finite', 'overflow', 'underflow'} for key in ('estimate_status', 'lower_status', 'upper_status'))
        assert extreme['upper_status'] == 'overflow' and extreme['upper'] is None and extreme['upper_text']
        from app.features.analytics import bootstrap_mean as module
        def forbidden(*args, **kwargs):pytest.fail('Preflight must not execute bootstrap resampling')
        monkeypatch.setattr(module, 'run', forbidden)
        checked = client.post(f'/api/datasets/{dataset}/analysis/validate', json=base)
        assert checked.status_code == 200 and checked.json()['valid'], checked.text
        for override in ({'observation_unit': 'time'}, {'execution_mode': 'latest'}, {'persist_model': True},
                         {'scenario_run_id': 'never-look-up', 'scenario': {'values': {'skew': 1}}}):
            rejected = client.post(f'/api/datasets/{dataset}/analysis', json={**base, **override})
            assert rejected.status_code == 422, rejected.text
        def denied(*args):raise HTTPException(403, 'Not authorized')
        monkeypatch.setattr(agent.jobs, 'get', denied)
        with pytest.raises(HTTPException) as error:
            agent.analysis_result(agent.AnalysisResultTool(job_id='private', column_index=100000))
        assert error.value.status_code == 403
