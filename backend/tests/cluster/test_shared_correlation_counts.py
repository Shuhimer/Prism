from contextlib import contextmanager
from app.cluster import shared_boards
from app.cluster.shared_boards import public_correlation_pair_counts, public_correlation_plot


def test_public_correlation_projection_keeps_pairwise_n_only_for_displayed_dimensions():
    tables = [
        {'title': 'Pairwise observation counts', 'columns': ['column', 'a', 'b', 'private'], 'rows': [
            {'column': 'a', 'a': 10, 'b': 7, 'private': 1},
            {'column': 'b', 'a': 7, 'b': 9, 'private': 2},
            {'column': 'private', 'a': 1, 'b': 2, 'private': 8},
        ]},
    ]
    plot = {'kind': 'heatmap', 'labels': ['a', 'b'], 'data': [[0, 0, 1], [1, 0, .4], [0, 1, .4], [1, 1, 1]]}
    projected_plot = public_correlation_plot(plot, tables)
    assert projected_plot['correlation_matrix'] is True
    assert projected_plot['data'][1] == [1, 0, .4, 7]
    assert 'private' not in projected_plot['labels']

    coefficient_table = {'title': '상관계수', 'columns': ['column', 'a', 'b'], 'rows': []}
    projected_counts = public_correlation_pair_counts(coefficient_table, tables)
    assert projected_counts == {'a': {'a': 10, 'b': 7}, 'b': {'a': 7, 'b': 9}}
    assert 'private' not in projected_counts


def test_shared_analysis_route_returns_pairwise_evidence_for_plot_and_coefficient_table(monkeypatch):
    source = {
        'method': 'correlation', 'dataset_id': 'dataset', 'source_rows': 10,
        'used_rows': 10, 'dropped_rows': 0,
        'tables': [
            {'title': '상관계수', 'columns': ['column', 'a', 'b'], 'rows': [
                {'column': 'a', 'a': 1., 'b': .4}, {'column': 'b', 'a': .4, 'b': 1.},
            ]},
            {'title': 'Pairwise observation counts', 'columns': ['column', 'a', 'b'], 'rows': [
                {'column': 'a', 'a': 10, 'b': 7}, {'column': 'b', 'a': 7, 'b': 9},
            ]},
        ],
        'plot': {'kind': 'heatmap', 'labels': ['a', 'b'], 'data': [[0, 0, 1.], [1, 0, .4], [0, 1, .4], [1, 1, 1.]]},
        'metrics': [], 'notes': [],
    }
    widget = {'runId': 'run', 'datasetId': 'dataset', 'view': 'plot', 'tableIndex': 0}

    @contextmanager
    def connection():
        yield object()

    @contextmanager
    def fake_scope(*args):
        yield

    monkeypatch.setattr(shared_boards, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared_boards.db, 'connection', connection)
    monkeypatch.setattr(shared_boards, 'access', lambda *args, **kwargs: {'owner_subject': 'owner', 'workspace': 'workspace'})
    monkeypatch.setattr(shared_boards, 'widget_from', lambda *args: widget)
    monkeypatch.setattr(shared_boards, 'scope', fake_scope)
    monkeypatch.setattr(shared_boards.repository, 'get', lambda *args, **kwargs: {
        'kind': 'analysis', 'status': 'succeeded', 'created_at': 'now', 'result': {'analysis': source},
    })

    plot_result = shared_boards.analysis('grant', 'widget')['result']
    assert plot_result['plot']['correlation_matrix'] is True
    assert plot_result['plot']['data'][1] == [1, 0, .4, 7]
    widget['view'] = 'table'
    table_result = shared_boards.analysis('grant', 'widget')['result']
    assert table_result['tables'][0]['pairwise_counts'] == {'a': {'a': 10, 'b': 7}, 'b': {'a': 7, 'b': 9}}
    assert len(table_result['tables']) == 1
