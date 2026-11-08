"""C04 time-only permission and full-validation/latest-display separation."""
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import storage
from app.cluster import shared_boards as shared
from app.main import app


@pytest.fixture
def ohlc_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'ohlc-shared.sqlite3')
    with TestClient(app) as client:
        yield client


def frame():
    return pd.DataFrame({
        'time': [*pd.date_range('2025-01-01', periods=7, tz='UTC'), pd.NaT],
        'open': [1., 2., 3., 4., 5., 6., 3., 1.],
        'close': [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 4., 1.],
        'low': [.5, 1.5, 2.5, 3.5, 4.5, 5.5, 100., 0.],
        'high': [2., 3., 4., 5., 6., 7., 0., 2.],
    })


def config():
    return {'kind': 'candlestick', 'x': 'time', 'y': 'open', 'secondary_y': 'close',
            'lower': 'low', 'upper': 'high', 'max_points': 3}


def test_real_ohlc_latest_valid_window_and_public_time_only_predicates(ohlc_client):
    client = ohlc_client
    dataset = storage.save('private candle source', frame())['id']
    response = client.post(f'/api/datasets/{dataset}/chart', json=config())
    assert response.status_code == 200, response.text
    result = response.json()
    receipt = result['ohlc']
    assert receipt['source_rows'] == 8 and receipt['valid_rows'] == 6
    assert receipt['excluded_rows'] == 2 and receipt['displayed_rows'] == 3 and receipt['older_valid_rows'] == 3
    assert [row['open'] for row in result['data']] == [4., 5., 6.]
    widgets = [{'id': 'candles', 'datasetId': dataset, 'config': config()}]
    roles = shared.selectable_columns(widgets, dataset, {
        'time': 'TIMESTAMP WITH TIME ZONE', 'open': 'DOUBLE', 'close': 'DOUBLE', 'low': 'DOUBLE', 'high': 'DOUBLE'})
    assert roles == {'time': {'range'}}
    for choice in result['selections']:
        assert len(choice['conditions']) == 1 and choice['conditions'][0]['column'] == 'time'
    selected = client.post(f'/api/datasets/{dataset}/chart', json={
        **config(), 'cross_filters': result['selections'][0]['conditions']})
    assert selected.status_code == 200, selected.text
    assert selected.json()['source_rows'] == 1 and len(selected.json()['data']) == 1
    result['provenance'] = {'dataset_id': dataset}
    job = {'id': 'ohlc', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
           'updated_at': '', 'error': None, 'result': {'value': result}}
    public = shared.scoped_job(job, 'grant')['result']['value']
    assert public['ohlc'] == receipt and dataset not in json.dumps(public)


def test_duplicate_ohlc_time_is_rejected_outside_the_display_window(ohlc_client):
    client = ohlc_client
    source = frame().iloc[:6]
    source = pd.concat([source, source.iloc[:1]], ignore_index=True)
    dataset = storage.save('duplicate older candle', source)['id']
    response = client.post(f'/api/datasets/{dataset}/chart', json=config())
    assert response.status_code == 422, response.text


def test_one_flat_candle_may_reuse_one_numeric_column(ohlc_client):
    client = ohlc_client
    dataset = storage.save('one flat candle', pd.DataFrame({
        'time': pd.to_datetime(['2025-01-01'], utc=True), 'price': [5.]}))['id']
    response = client.post(f'/api/datasets/{dataset}/chart', json={
        'kind': 'candlestick', 'x': 'time', 'y': 'price', 'secondary_y': 'price', 'lower': 'price', 'upper': 'price'})
    assert response.status_code == 200, response.text
    assert response.json()['data'][0]['direction'] == 'flat'
