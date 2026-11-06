import io
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import storage
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'test.sqlite3')


def upload(content, name='test.csv'):
    return client.post('/api/datasets', files={'file': (name, content)})


@pytest.fixture
def sample():
    response = client.post('/api/demo')
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize('extension', ['csv', 'json', 'parquet', 'xlsx'])
def test_import_formats_and_persistence(extension):
    frame = pd.DataFrame({'category': ['A', 'B', 'A'], 'value': [1., 2., 3.]})
    stream = io.BytesIO()
    if extension == 'csv':
        content = frame.to_csv(index=False).encode('utf-8-sig')
    elif extension == 'json':
        content = frame.to_json(orient='records').encode()
    elif extension == 'parquet':
        frame.to_parquet(stream, index=False)
        content = stream.getvalue()
    else:
        frame.to_excel(stream, index=False)
        content = stream.getvalue()
    response = upload(content, f'test.{extension}')
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['rows'] == 3
    assert result['summary'][0]['mean'] == 2
    assert client.get(f"/api/datasets/{result['id']}").json()['preview'][1]['value'] == 2
    assert client.get('/api/datasets').json()[0]['id'] == result['id']


@pytest.mark.parametrize('content,name', [(b'not data', 'file.exe'), (b'{}', 'data.json'), (b'[{"a":{"nested":1}}]', 'data.json'), (b'garbage', 'data.parquet'), (b'garbage', 'data.xlsx')])
def test_invalid_formats(content, name):
    assert upload(content, name).status_code == 422


@pytest.mark.parametrize('kind', ['line', 'area', 'bar', 'horizontal', 'stacked', 'scatter', 'bubble', 'histogram', 'box', 'pie', 'donut', 'heatmap', 'radar', 'funnel', 'treemap', 'waterfall'])
def test_all_chart_types(sample, kind):
    config = {'kind': kind, 'x': 'cost' if kind in {'scatter', 'bubble'} else 'category', 'y': 'revenue', 'group': 'region', 'size': 'orders'}
    response = client.post(f"/api/datasets/{sample['id']}/chart", json=config)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['kind'] == kind
    assert result['source_rows'] == 240
    assert result['data']


def test_chart_aggregation_uses_full_dataset_and_filters():
    result = upload(b'category,value\n' + b'A,2\n' * 300 + b'B,4\n' * 300).json()
    url = f"/api/datasets/{result['id']}/chart"
    response = client.post(url, json={'kind': 'bar', 'x': 'category', 'y': 'value', 'aggregation': 'sum'})
    assert response.json()['data'] == [{'label': 'A', 'value': 600}, {'label': 'B', 'value': 1200}]
    config = {'kind': 'histogram', 'y': 'value', 'filter_column': 'value', 'filter_op': 'gt', 'filter_value': '2'}
    filtered = client.post(url, json=config).json()
    assert filtered['source_rows'] == 300
    assert sum(row['value'] for row in filtered['data']) == 300
    config['filter_value'] = 'not a number'
    assert client.post(url, json=config).status_code == 422


def test_boxplot_quartiles_and_outliers():
    result = upload(b'value\n1\n2\n3\n4\n5\n6\n100\n').json()
    data = client.post(f"/api/datasets/{result['id']}/chart", json={'kind': 'box', 'y': 'value'}).json()['data'][0]
    assert data['values'] == [1, 2.5, 4, 5.5, 6]
    assert data['outliers'] == [100]


@pytest.mark.parametrize('method', ['descriptive', 'correlation', 'anova', 'regression', 'kmeans', 'dbscan', 'pca', 'isolation_forest'])
def test_analysis_methods(sample, method):
    config = {'method': method, 'features': ['revenue', 'cost'], 'target': 'orders', 'group': 'category'}
    response = client.post(f"/api/datasets/{sample['id']}/analysis", json=config)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['method'] == method
    if method=='anova':
        assert result['row_accounting']=='per_column' and result['used_rows'] is None
        assert [entry['column'] for entry in result['column_results']]==['revenue','cost']
        assert all(entry['status']=='succeeded' and entry['result']['used_rows']==240 for entry in result['column_results'])
    else:
        assert result['used_rows'] == 240
    assert result['tables']
    json.dumps(result, allow_nan=False)


def test_welch_and_missing_rows():
    data = upload(b'group,value,other\nA,1,2\nA,3,3\nA,4,5\nB,6,7\nB,7,8\nB,9,9\nB,,10\n').json()
    response = client.post(f"/api/datasets/{data['id']}/analysis", json={'method': 'ttest', 'features': ['value'], 'group': 'group'})
    result = response.json()
    assert response.status_code == 200
    assert result['used_rows'] == 6
    assert result['dropped_rows'] == 1
    assert result['metrics'][1]['value'] < .05


def test_analysis_validation(sample):
    url = f"/api/datasets/{sample['id']}/analysis"
    for config in [{'method': 'kmeans', 'features': ['region']}, {'method': 'regression', 'features': ['revenue'], 'target': 'revenue'}, {'method': 'ttest', 'features': ['revenue'], 'group': 'category'}]:
        assert client.post(url, json=config).status_code == 422


@pytest.mark.parametrize('format', ['csv', 'json', 'parquet', 'xlsx'])
def test_export_roundtrip(sample, format):
    response = client.get(f"/api/datasets/{sample['id']}/export?format={format}")
    assert response.status_code == 200
    imported = upload(response.content, f'roundtrip.{format}')
    assert imported.status_code == 200, imported.text
    assert imported.json()['rows'] == sample['rows']
    assert imported.json()['summary'][0]['mean'] == pytest.approx(sample['summary'][0]['mean'])


def test_spreadsheet_formula_export_safety():
    data = upload(b'text,value\n=1+1,2\n').json()
    csv = client.get(f"/api/datasets/{data['id']}/export?format=csv").content.decode('utf-8-sig')
    assert "'=1+1" in csv
    excel = client.get(f"/api/datasets/{data['id']}/export?format=xlsx")
    import openpyxl
    workbook = openpyxl.load_workbook(io.BytesIO(excel.content))
    assert workbook.active['A2'].value == '=1+1'
    assert workbook.active['A2'].data_type == 's'


def test_missing_dataset():
    assert client.get('/api/datasets/missing').status_code == 404


def test_count_chart_for_text_only_data():
    dataset = upload(b'category\nA\nB\nA\n').json()
    response = client.post(f"/api/datasets/{dataset['id']}/chart", json={'kind': 'bar', 'x': 'category', 'y': 'category', 'aggregation': 'count'})
    assert response.status_code == 200
    assert response.json()['data'] == [{'label': 'A', 'value': 2}, {'label': 'B', 'value': 1}]


def test_radar_reports_display_limit():
    dataset = upload(('category,value\n' + '\n'.join(f'item{i:02d},{i}' for i in range(30))).encode()).json()
    response = client.post(f"/api/datasets/{dataset['id']}/chart", json={'kind': 'radar', 'x': 'category', 'y': 'value'})
    assert response.status_code == 200
    assert response.json()['truncated'] is True
    assert len(response.json()['data']) == 20


def test_mining_keeps_columns_that_share_output_names():
    dataset = upload(b'source_row,cluster\n1,10\n2,11\n3,12\n8,25\n9,26\n10,27\n').json()
    response = client.post(f"/api/datasets/{dataset['id']}/analysis", json={'method': 'kmeans', 'features': ['source_row', 'cluster'], 'k': 2})
    assert response.status_code == 200
    result = response.json()
    table = result['tables'][1]
    assert table['rows'][0]['source_row'] == 1
    assert table['rows'][0]['cluster'] == 10
    assert '_source_row' in table['columns']
    assert '_cluster' in table['columns']
    assert result['parameters']['k'] == 2
