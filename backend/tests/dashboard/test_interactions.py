import pytest
from fastapi.testclient import TestClient

from app import storage
from app.main import app

client = TestClient(app)


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'interactions.sqlite3')
    response = client.post('/api/datasets', files={'file': ('linked.csv', b'category,region,x,y\nA,East,0,10\nA,West,1,20\nB,East,2,30\nB,West,3,40\nC,East,4,50\nC,West,5,60\n')})
    assert response.status_code == 200
    return response.json()['id']


def chart(dataset, **config):
    return client.post(f'/api/datasets/{dataset}/chart', json={'kind': 'bar', 'x': 'category', 'y': 'y', **config})


def test_category_click_recalculates_other_chart(dataset):
    source = chart(dataset).json()
    choice = source['selections'][0]
    response = chart(dataset, x='region', cross_filters=choice['conditions'])
    assert response.status_code == 200
    result = response.json()
    assert result['source_rows'] == 2
    assert result['total_rows'] == 6
    assert result['data'] == [{'label': 'East', 'value': 10}, {'label': 'West', 'value': 20}]
    # Interactive requests do not change the original dataset or chart definition.
    assert chart(dataset).json()['source_rows'] == 6
    assert client.get(f'/api/datasets/{dataset}').json()['rows'] == 6


def test_multiple_filters_are_and_values_are_or(dataset):
    conditions = [{'column': 'category', 'operator': 'in', 'values': ['A', 'B']}, {'column': 'region', 'operator': 'in', 'values': ['East']}]
    result = chart(dataset, cross_filters=conditions).json()
    assert result['source_rows'] == 2
    assert result['data'] == [{'label': 'A', 'value': 10}, {'label': 'B', 'value': 30}]


def test_static_chart_filter_and_linked_filter_both_apply(dataset):
    result = chart(dataset, filter_column='x', filter_op='gt', filter_value='0', cross_filters=[{'column': 'category', 'operator': 'in', 'values': ['A']}]).json()
    assert result['source_rows'] == 1
    assert result['data'][0]['value'] == 20


def test_scatter_point_preserves_exact_coordinates(dataset):
    scatter = chart(dataset, kind='scatter', x='x').json()
    choice = scatter['selections'][2]
    result = chart(dataset, cross_filters=choice['conditions']).json()
    assert result['source_rows'] == 1
    assert result['data'] == [{'label': 'B', 'value': 30}]


def test_scatter_rectangle_filters_full_data(dataset):
    conditions = [{'column': 'x', 'operator': 'range', 'lower': 1, 'upper': 4}, {'column': 'y', 'operator': 'range', 'lower': 25, 'upper': 55}]
    result = chart(dataset, cross_filters=conditions).json()
    assert result['source_rows'] == 3
    assert result['data'] == [{'label': 'B', 'value': 70}, {'label': 'C', 'value': 50}]


def test_histogram_uses_exact_bounds_and_excludes_next_bin(dataset):
    histogram = chart(dataset, kind='histogram', y='x', bins=5).json()
    for index, selection in enumerate(histogram['selections']):
        result = chart(dataset, cross_filters=selection['conditions']).json()
        assert result['source_rows'] == histogram['data'][index]['value']
    assert histogram['selections'][0]['conditions'][0]['upper_inclusive'] is False
    assert histogram['selections'][-1]['conditions'][0]['upper_inclusive'] is True
    assert sum(chart(dataset, cross_filters=s['conditions']).json()['source_rows'] for s in histogram['selections']) == 6


def test_stacked_bar_carries_category_and_group(dataset):
    source = chart(dataset, kind='stacked', group='region').json()
    selected = source['selections'][1]
    assert len(selected['conditions']) == 2
    assert chart(dataset, cross_filters=selected['conditions']).json()['source_rows'] == 1


def test_box_selection_uses_group_not_summary_statistics(dataset):
    source = chart(dataset, kind='box').json()
    result = chart(dataset, cross_filters=source['selections'][1]['conditions']).json()
    assert result['source_rows'] == 2
    assert result['data'] == [{'label': 'B', 'value': 70}]


@pytest.mark.parametrize('kind', ['bar', 'scatter', 'box', 'histogram', 'heatmap', 'radar', 'donut'])
def test_no_matches_is_an_empty_chart_not_an_error(dataset, kind):
    response = chart(dataset, kind=kind, **({'x':'x'} if kind=='scatter' else {}), cross_filters=[{'column': 'category', 'operator': 'in', 'values': ['not-present']}])
    assert response.status_code == 200
    result = response.json()
    assert result['empty'] is True
    assert result['source_rows'] == 0
    assert result['data'] == []
    assert result['total_rows'] == 6


@pytest.mark.parametrize('condition', [
    {'column': 'missing', 'operator': 'in', 'values': ['A']},
    {'column': 'x', 'operator': 'range', 'lower': 10, 'upper': 1},
    {'column': 'x', 'operator': 'range'},
    {'column': 'category', 'operator': 'range', 'lower': 1},
    {'column': 'category', 'operator': 'in', 'values': []},
])
def test_invalid_conditions_are_rejected(dataset, condition):
    assert chart(dataset, cross_filters=[condition]).status_code == 422


def test_scatter_selection_uses_original_float_precision(dataset):
    response = client.post('/api/datasets', files={'file': ('precision.csv', b'x,y\n0.1234567890123456,0.9876543210987654\n0.5,0.7\n')})
    identifier = response.json()['id']
    scatter = chart(identifier, kind='scatter', x='x', y='y').json()
    condition = scatter['selections'][0]['conditions']
    assert condition[0]['lower'] == 0.1234567890123456
    result = chart(identifier, x='x', y='y', cross_filters=condition).json()
    assert result['source_rows'] == 1
