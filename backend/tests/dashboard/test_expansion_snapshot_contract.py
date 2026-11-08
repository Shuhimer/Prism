"""C01 public rendering retains semantics while saved analyses remain snapshots."""
import copy
import json
from contextlib import nullcontext
from decimal import Decimal

import pandas as pd
import pytest

from app import analysis_runs, jobs, sql_analysis, storage
from app.analysis import AnalysisConfig
from app.charts import ChartConfig
from app.cluster import shared_boards as shared
from fastapi import HTTPException
from app.features.dashboards import service
from app.features.dashboards.schemas import BoardBody


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'snapshots.sqlite3')
    return storage.save('private source', pd.DataFrame({
        'category': ['A'] * 15 + ['B'] * 15 + [None],
        'code': [1] * 8 + [7] * 5 + [42] * 2 + [1] * 2 + [7] * 6 + [42] * 7 + [1],
        'measure': list(range(31)),
    }))['id']


def test_shared_ecdf_selection_roles_are_measured_y_and_group():
    widgets = [{'id': 'ecdf', 'datasetId': 'data', 'config': {
        'kind': 'ecdf', 'y': 'measure', 'group': 'category'}}]
    roles = shared.selectable_columns(widgets, 'data', {
        'measure': 'DOUBLE', 'category': 'VARCHAR', 'secret': 'DOUBLE'})
    assert roles == {'measure': {'range'}, 'category': {'in'}}
    assert shared.selectable_columns(widgets, 'other', {}) == {}
    assert shared.selectable_columns([{**widgets[0], 'placed': False}], 'data', {}) == {}


def test_shared_ecdf_endpoint_accepts_only_derived_filter_roles(monkeypatch):
    widget = {'id': 'ecdf', 'datasetId': 'data', 'config': {
        'kind': 'ecdf', 'y': 'measure', 'group': 'category'}}
    board = {'grant_id': 'grant', 'widgets': [widget], 'owner_subject': 'owner', 'workspace': 'source', 'revision': 1}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared, 'board_selection_columns', lambda board, dataset:
                        shared.selectable_columns(board['widgets'], dataset, {
                            'measure': 'DOUBLE', 'category': 'VARCHAR', 'secret': 'DOUBLE'}))
    submitted = []
    def submit(kind, payload, **kwargs):
        submitted.append(payload)
        raise RuntimeError('authorized submission')
    monkeypatch.setattr(shared.repository, 'submit', submit)
    for condition in [
        {'column': 'secret', 'operator': 'range', 'lower': 0, 'upper': 5},
        {'column': 'category', 'operator': 'range', 'lower': 0, 'upper': 5},
    ]:
        with pytest.raises(HTTPException) as error:
            shared.chart('grant', 'ecdf', shared.ChartBody(cross_filters=[condition]))
        assert error.value.status_code == 422 and not submitted
    conditions = [{'column': 'measure', 'operator': 'range', 'upper': 5},
                  {'column': 'category', 'operator': 'in', 'values': ['A']}]
    with pytest.raises(RuntimeError, match='authorized submission'):
        shared.chart('grant', 'ecdf', shared.ChartBody(cross_filters=conditions))
    assert submitted[0]['spec']['y'] == 'measure'
    assert submitted[0]['spec']['group'] == 'category'
    assert [c['column'] for c in submitted[0]['spec']['cross_filters']] == ['measure', 'category']


def test_public_ecdf_receipt_preserves_representation_without_provenance():
    receipt = {'mode': 'binned', 'approximate': True, 'coordinate_type': 'float64',
               'projection_warning': 'Values projected to DOUBLE may lose precision.',
               'edges': [0., 1., 2.], 'valid_rows': 3, 'excluded_rows': 1,
               'group_counts': [{'group': 'A', 'count': 3}]}
    value = {'distribution': receipt, 'x_axis_type': 'value', 'x_label': 'measure',
             'y_label': 'Approximate cumulative proportion',
             'data': [{'x': 1., 'value': 2 / 3}],
             'provenance': {'dataset_id': 'private-source', 'path': '/private/file.parquet'}}
    job = {'id': 'job', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
           'updated_at': '', 'error': None, 'payload': {'identifier': 'private-source'},
           'result': {'value': value}}
    result = shared.scoped_job(job, 'grant')['result']['value']
    assert result['distribution'] == receipt
    assert result['x_label'] == 'measure' and result['y_label'].startswith('Approximate')
    assert 'private-source' not in json.dumps(result)
    assert value['provenance']['dataset_id'] == 'private-source'


def test_real_decimal_ecdf_public_response_retains_approximation_and_projection_warning(dataset):
    from app.features.visualization.service import prepare
    identifier = storage.save('private decimal source', pd.DataFrame({
        'measure': [Decimal(2 ** 53 + i * 4) for i in range(5002)],
        'category': ['A' if i % 2 else 'B' for i in range(5002)],
    }))['id']
    value = prepare(identifier, ChartConfig(kind='ecdf', y='measure', group='category', bins=15))
    receipt = value['distribution']
    assert receipt['approximate'] is True and receipt['projection_warning']
    assert receipt['valid_rows'] == 5002 and receipt['coordinate_type'] == 'float64'
    value['provenance'] = {'dataset_id': identifier, 'definition': storage.definition(identifier)}
    job = {'id': 'cdf', 'kind': 'chart', 'status': 'succeeded', 'created_at': '',
           'updated_at': '', 'error': None, 'result': {'value': value}}
    public = shared.scoped_job(job, 'grant')['result']['value']
    assert public['distribution'] == receipt
    assert public['x_label'] == value['x_label'] and public['y_label'] == value['y_label']
    assert identifier not in json.dumps(public)
    assert {c['column'] for choice in public['selections'] for c in choice['conditions']} == {'measure', 'category'}


def persisted(dataset, value):
    with storage.connect() as conn:
        jobs.create_job(conn, 'saved-categorical', 'analysis')
        conn.execute("UPDATE jobs SET status='succeeded',result=? WHERE id=?",
                     (json.dumps({'analysis': value}), 'saved-categorical'))
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)',
                     ('saved-categorical', json.dumps({'identifier': dataset})))


def test_saved_dashboard_and_public_rectangular_plot_never_refit(dataset, monkeypatch):
    config = AnalysisConfig(method='chi_square', features=['category', 'code'])
    original = sql_analysis.run(dataset, config)
    assert len(original['tables']) == 4
    assert len(original['plot']['x_labels']) != len(original['plot']['y_labels'])
    snapshot = copy.deepcopy(original)
    persisted(dataset, original)
    fresh = sql_analysis.run(dataset, config, [{'column': 'code', 'operator': 'in', 'values': ['1', '7']}])
    assert fresh['used_rows'] == 21 and original['used_rows'] == 30
    def forbid_refit(*args, **kwargs):
        pytest.fail('Restoring a saved analysis must never execute analysis again')
    monkeypatch.setattr(sql_analysis, 'run', forbid_refit)
    widgets = [{'id': 'analysis', 'kind': 'analysis', 'datasetId': dataset,
                'runId': 'saved-categorical', 'view': 'plot',
                'config': {'kind': 'bar', 'title': 'Association'}}]
    saved = service.put_dashboard('categorical-board', BoardBody(name='Saved results', widgets=widgets))
    assert saved['widgets'] == widgets
    filtered_widgets = copy.deepcopy(widgets)
    filtered_widgets[0]['config']['cross_filters'] = [
        {'column': 'code', 'operator': 'in', 'values': ['1', '7']}]
    changed = service.put_dashboard('categorical-board', BoardBody(
        name='Filtered dashboard', widgets=filtered_widgets, revision=saved['revision']))
    assert changed['widgets'][0]['config']['cross_filters'][0]['values'] == ['1', '7']
    assert analysis_runs.get('saved-categorical')['result'] == snapshot
    board = {'grant_id': 'grant', 'workspace': 'source', 'owner_subject': 'owner', 'widgets': widgets}
    monkeypatch.setattr(shared, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared.db, 'connection', lambda: nullcontext(object()))
    monkeypatch.setattr(shared, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(shared.repository, 'get', lambda *args, **kwargs: {
        'kind': 'analysis', 'status': 'succeeded', 'created_at': '', 'result': {'analysis': snapshot}})
    public = shared.analysis('grant', 'analysis')['result']
    assert public['plot'] == snapshot['plot']
    assert 'dataset_id' not in public and 'provenance' not in public
    assert public['used_rows'] == 30
    # Shared views expose only the selected saved table and never lose any of
    # the four scientific outputs through a generic plot/table allowlist.
    for index, expected in enumerate(snapshot['tables']):
        widgets[0].update(view='table', tableIndex=index)
        public_table = shared.analysis('grant', 'analysis')['result']
        assert public_table['tables'] == [expected]
        assert public_table['plot'] is None
        assert 'dataset_id' not in public_table and 'provenance' not in public_table
    assert snapshot == original
