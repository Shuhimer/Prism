"""C07 derived lags never authorize original observation predicates."""
from contextlib import nullcontext

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import storage
from app.cluster import shared_boards as shared
from app.main import app


def test_acf_has_no_shared_selectable_columns_or_lag_zero_predicate(monkeypatch):
    widget = {'id': 'acf', 'datasetId': 'data', 'config': {'kind': 'acf', 'x': 'order', 'y': 'measure'}}
    board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source', 'revision': 1}
    columns = {'order': 'BIGINT', 'measure': 'DOUBLE', 'lag': 'BIGINT'}
    assert shared.selectable_columns(board['widgets'], 'data', columns) == {}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared, 'board_selection_columns', lambda *args: {})
    called = []
    monkeypatch.setattr(shared.repository, 'submit', lambda *args, **kwargs: called.append(1))
    for column in ('order', 'measure', 'lag'):
        with pytest.raises(HTTPException) as denied:
            shared.chart('grant', 'acf', shared.ChartBody(cross_filters=[{
                'column': column, 'operator': 'range', 'lower': 0, 'upper': 0}]))
        assert denied.value.status_code == 422 and not called


def test_constant_acf_is_unavailable_but_constant_decomposition_is_valid(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'constant-ordered.sqlite3')
    with TestClient(app) as client:
        dataset = storage.save('constant baseline', pd.DataFrame({'order': range(8), 'measure': [9.] * 8}))['id']
        acf = client.post(f'/api/datasets/{dataset}/chart', json={'kind': 'acf', 'x': 'order', 'y': 'measure'})
        assert acf.status_code == 422, acf.text
        for model in ('additive', 'multiplicative'):
            decomposition = client.post(f'/api/datasets/{dataset}/analysis', json={
                'method': 'seasonal_decompose', 'features': ['measure'], 'order_column': 'order',
                'hyperparameters': {'seasonal_period': 4, 'seasonal_model': model}})
            assert decomposition.status_code == 200, decomposition.text
            assert decomposition.json()['decomposition']['selected_rows'] == 8


@pytest.mark.parametrize('invalid', ['duplicate_old', 'missing_selected'])
def test_public_order_validation_scope_and_no_missing_compression(tmp_path, monkeypatch, invalid):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'invalid-ordered.sqlite3')
    frame = pd.DataFrame({'order': range(12), 'measure': [7., 9., 11., 13.] * 3})
    if invalid == 'duplicate_old':
        frame = pd.concat([frame.iloc[:1], frame], ignore_index=True)
    else:
        frame.loc[10, 'measure'] = None
    with TestClient(app) as client:
        dataset = storage.save('invalid chronological source', frame)['id']
        chart = client.post(f'/api/datasets/{dataset}/chart', json={
            'kind': 'acf', 'x': 'order', 'y': 'measure', 'series_window_rows': 8})
        analysis = client.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'seasonal_decompose', 'features': ['measure'], 'order_column': 'order',
            'hyperparameters': {'seasonal_period': 4, 'series_window_rows': 8}})
        assert chart.status_code == analysis.status_code == 422, (chart.text, analysis.text)


def test_incoming_shared_line_date_filter_recomputes_acf_without_granting_lags(tmp_path, monkeypatch):
    from app import execution
    from app.charts import ChartConfig
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'acf-incoming.sqlite3')
    dates = pd.date_range('2025-01-01', periods=12, tz='UTC').delete(3)
    with TestClient(app) as client:
        dataset = storage.save('series with an older gap', pd.DataFrame({
            'time': dates, 'measure': [float(i % 4) for i in range(len(dates))]}))['id']
        acf = {'id': 'acf', 'datasetId': dataset, 'config': {'kind': 'acf', 'x': 'time', 'y': 'measure'}}
        line = {'id': 'line', 'datasetId': dataset, 'config': {'kind': 'line', 'x': 'time', 'y': 'measure'}}
        board = {'grant_id': 'grant', 'widgets': [acf, line], 'owner_subject': 'local', 'workspace': 'local', 'revision': 1}
        columns = {column['name']: column['dtype'] for column in storage.get(dataset)['columns']}
        assert shared.selectable_columns([acf], dataset, columns) == {}
        assert shared.selectable_columns([acf, line], dataset, columns) == {'time': {'range'}}
        class Connection:
            def execute(self, *args, **kwargs):return None
        monkeypatch.setattr(shared, 'cluster_only', lambda: None)
        monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(Connection()))
        monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
        submissions = []
        def execute_chart(kind, payload, **kwargs):
            # Only grant/repository transport is replaced; execute the actual
            # filtered chart/regular-grid/FFT pipeline under the owner's scope.
            assert kind == 'chart'
            submissions.append(payload)
            value = execution.chart(payload['identifier'], ChartConfig(**payload['spec']))
            return {'id': 'computed-acf', 'kind': kind, 'status': 'succeeded', 'created_at': '',
                    'updated_at': '', 'error': None, 'result': {'value': value}}
        monkeypatch.setattr(shared.repository, 'submit', execute_chart)
        epoch = lambda text: pd.Timestamp(text, tz='UTC').value / 1e6
        response = client.post('/api/shared-dashboards/grant/widgets/acf/chart', json={'cross_filters': [
            {'column': 'time', 'operator': 'range', 'lower': epoch('2025-01-05'), 'upper': epoch('2025-01-12')}]})
        assert response.status_code == 202, response.text
        value = response.json()['result']['value']
        assert value['source_rows'] == value['acf']['selected_rows'] == 8
        assert value['selections'] == [] and value['acf']['selection_scope'] == 'none'
        irregular = client.post('/api/shared-dashboards/grant/widgets/acf/chart', json={'cross_filters': [
            {'column': 'time', 'operator': 'range', 'lower': epoch('2025-01-01'), 'upper': epoch('2025-01-10')}]})
        assert irregular.status_code == 422 and 'irregular' in irregular.text.lower(), irregular.text
        assert len(submissions) == 2
