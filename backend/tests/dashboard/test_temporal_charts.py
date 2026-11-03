"""Temporal coordinates must survive aggregation and linked filtering in both engines."""
from datetime import datetime, timezone
import io
import polars as pl
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app

client = TestClient(app)

@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'time.sqlite3')
    data = pl.DataFrame({
        'time': [datetime(2025, 1, day, tzinfo=timezone.utc) for day in [10, 1, 2]] + [None],
        'day': [datetime(2025, 1, day).date() for day in [10, 1, 2]] + [None],
        'x': [10, 1, 2, None], 'y': [30, 10, 20, 99], 'category': ['a', 'b', 'c', 'missing'],
    })
    stream = io.BytesIO(); data.write_parquet(stream)
    response = client.post('/api/datasets', files={'file': ('time.parquet', stream.getvalue())})
    assert response.status_code == 200, response.text
    return response.json()['id']

def chart(dataset, **options):
    response = client.post(f'/api/datasets/{dataset}/chart', json={'kind': 'scatter', 'x': 'time', 'y': 'y', **options})
    assert response.status_code == 200, response.text
    return response.json()

@pytest.mark.parametrize('column', ['time', 'day'])
@pytest.mark.parametrize('kind', ['scatter', 'bubble', 'line', 'area', 'bar', 'horizontal'])
def test_time_coordinates_and_selection(dataset, column, kind):
    result = chart(dataset, kind=kind, x=column)
    assert result['x_axis_type'] == 'time'
    assert len(result['data']) == 3
    assert result['source_rows'] == 4
    points = result['data']
    if kind not in {'scatter', 'bubble'}:
        assert [row['value'] for row in points] == [10, 20, 30]
        assert (points[2]['x'] - points[1]['x']) / (points[1]['x'] - points[0]['x']) == 8
    filtered = chart(dataset, kind='bar', x='category', cross_filters=result['selections'][0]['conditions'])
    assert filtered['source_rows'] == 1
    assert len(filtered['data']) == 1


def test_temporal_brush_and_exclusive_bound(dataset):
    start = datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000
    result = chart(dataset, cross_filters=[{'column': 'time', 'operator': 'range', 'lower': start, 'upper': start + 86400000, 'upper_inclusive': False}])
    assert result['source_rows'] == 1
    assert result['data'][0]['y'] == 10


def test_numeric_line_order_and_category_semantics(dataset):
    result = chart(dataset, kind='line', x='x')
    assert result['x_axis_type'] == 'value'
    assert [row['x'] for row in result['data']] == [1, 2, 10]
    result = chart(dataset, kind='line', x='category')
    assert result['x_axis_type'] == 'category'
    assert len(result['data']) == 4


def test_csv_dates_are_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'csv.sqlite3')
    response = client.post('/api/datasets', files={'file': ('time.csv', b'time,y\n2025-01-10,30\n2025-01-01,10\n2025-01-02,20\n')})
    assert response.status_code == 200, response.text
    assert chart(response.json()['id'])['x_axis_type'] == 'time'


def test_timezone_and_submillisecond_selection(tmp_path, monkeypatch):
    from datetime import timedelta
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'zone.sqlite3')
    instant = datetime(2025, 1, 1, 9, 0, 0, 123456, tzinfo=timezone(timedelta(hours=9)))
    data = pl.DataFrame({'time': [instant, instant + timedelta(microseconds=100)], 'y': [1, 2]})
    stream = io.BytesIO(); data.write_parquet(stream)
    response = client.post('/api/datasets', files={'file': ('zone.parquet', stream.getvalue())})
    assert response.status_code == 200, response.text
    identifier = response.json()['id']
    result = chart(identifier)
    assert result['data'][0]['x'] == pytest.approx(1735689600123.456, abs=.001, rel=0)
    assert result['data'][1]['x'] > result['data'][0]['x']
    result = chart(identifier, cross_filters=result['selections'][0]['conditions'])
    assert result['source_rows'] == 1
    assert result['data'][0]['y'] == 1
