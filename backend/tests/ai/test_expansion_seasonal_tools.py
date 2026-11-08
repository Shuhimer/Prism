"""C07 actual ordered-provider submission exposes phase aggregates, not rows."""
import json
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.main import app
from ..support.agent import configured, request, tool


def finished(client, identifier):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        if job['status'] == 'succeeded':return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('Classical decomposition did not finish')


def test_actual_seasonal_provider_latest_calendar_scope_and_aggregate_privacy(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'seasonal-tools.sqlite3')
    values = [7., 9., 11., 13.] * 3
    values[0] = None
    with TestClient(app) as client:
        dataset = storage.save('monthly source', pd.DataFrame({
            'time': pd.date_range('2024-01-01', periods=12, freq='MS', tz='America/New_York'),
            'measure': values}))['id']
        config = {'method': 'seasonal_decompose', 'features': ['measure'], 'order_column': 'time',
                  'sample_size': 5, 'hyperparameters': {'seasonal_period': 4, 'seasonal_model': 'additive',
                      'series_window_rows': 8, 'series_grid': 'calendar', 'series_time_zone': 'America/New_York'}}
        captured = {}
        def provider(messages, tools, deadline):
            receipts = {message['tool_call_id']: json.loads(message['content']) for message in messages if message['role'] == 'tool'}
            if not receipts:
                return {'tool_calls': [tool('analysis_catalog', {}, 'catalog'),
                    tool('validate_analysis', {'dataset_id': dataset, 'config': config}, 'check'),
                    tool('run_analysis', {'dataset_id': dataset, 'config': config}, 'run')]}
            captured['submitted'] = receipts
            return {'content': 'Submitted the explicit contiguous monthly window.'}
        monkeypatch.setattr(agent, 'provider', provider)
        reply = agent.chat(request(dataset))
        assert not any(item['summary'].startswith('Rejected') for item in reply['tools'])
        assert captured['submitted']['check']['valid']
        assert any('seasonal_decompose' in category['methods'] for category in captured['submitted']['catalog']['categories'])
        job = finished(client, captured['submitted']['run']['id'])
        source = job['result']['analysis']
        assert source['used_rows'] == 8
        scope = source['decomposition']['scope']
        assert scope['source_rows'] == 12 and scope['selected_rows'] == 8 and scope['older_rows'] == 4
        assert scope['grid_applied'] == 'calendar' and scope['cadence'] == 'month'
        assert scope['sampled'] is False and scope['measurement_validation_scope'] == 'selected_window'
        source['decomposition']['observed_values'] = ['private time rows']
        source['decomposition']['scope']['private_sql'] = 'private time rows'
        components = next(table for table in source['tables'] if table['title'] == 'Decomposition components')
        components['rows'][0]['private_observation'] = 'private time rows'
        phases = next(table for table in source['tables'] if table['title'] == 'Seasonal phase profile')
        phases['columns'].append('private_observation')
        phases['rows'][0]['private_observation'] = 'private time rows'
        monkeypatch.setattr(agent.jobs, 'get', lambda *args, **kwargs: job)
        def read_provider(messages, tools, deadline):
            receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
            if not receipts:return {'tool_calls': [tool('get_analysis_result', {'job_id': job['id']}, 'read')]}
            captured['summary'] = receipts[-1]
            return {'content': 'Read phase averages and reconstruction diagnostics.'}
        monkeypatch.setattr(agent, 'provider', read_provider)
        agent.chat(request(dataset))
        summary = captured['summary']
        assert {table['title'] for table in summary['tables']} == {'Seasonal phase profile', 'Decomposition summary'}
        assert summary['phase_summary']['raw_component_rows_included'] is False
        phase = next(table for table in summary['tables'] if table['title'] == 'Seasonal phase profile')
        assert [row['seasonal'] for row in phase['rows']] == pytest.approx([-3., -1., 1., 3.])
        assert 'private time rows' not in json.dumps(summary) and 'plot' not in summary


def test_phase_summary_omission_and_preflight_does_not_run_solver(tmp_path, monkeypatch):
    from app.features.analytics import seasonal_decomposition as module
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'seasonal-phases.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('many phase aggregates', pd.DataFrame({
            'order': range(128), 'measure': [10. + (i % 64) / 64 for i in range(128)]}))['id']
        config = {'method': 'seasonal_decompose', 'features': ['measure'], 'order_column': 'order',
                  'hyperparameters': {'seasonal_period': 64}}
        response = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
        assert response.status_code == 202, response.text
        job = finished(client, response.json()['id'])
        summary = agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
        assert summary['phase_summary']['total_phases'] == 64
        assert summary['phase_summary']['returned_phase_rows'] == 40
        assert summary['phase_summary']['omitted_phases'] == 24
        def forbidden(*args, **kwargs):pytest.fail('Preflight must not execute decomposition')
        monkeypatch.setattr(module, 'run_sql', forbidden)
        monkeypatch.setattr(module, '_decompose_values', forbidden)
        checked = client.post(f'/api/datasets/{dataset}/analysis/validate', json=config)
        assert checked.status_code == 200 and checked.json()['valid'], checked.text
