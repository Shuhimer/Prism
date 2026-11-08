"""New typed chart roles and statistical receipts across real service boundaries."""
import csv
from datetime import datetime, timedelta, timezone
import io
import json
import math
from uuid import uuid4

import pytest

from ..support.sharing_scenarios import wait


def population_csv(rows=10000):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['time', 'first', 'second', 'start', 'end', 'low', 'high',
                     'private_note', 'finish_time', 'batch', 'node_from', 'node_to'])
    origin = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for index in range(rows):
        start = float(index)
        end = start + math.sin(index / 5)
        writer.writerow([(origin + timedelta(seconds=index)).isoformat(),
                         'A' if index % 4 < 2 else 'B', 'X' if index % 2 == 0 else 'Y',
                         start, end, min(start, end) - 1, max(start, end) + 1,
                         'private-expansion-observation',
                         (origin + timedelta(seconds=index + 10)).isoformat(),
                         'batch' + str(index // 1000),
                         [-0.0, 1e-7, 0.0][index % 3], [1e-7, 0.0, -0.0][index % 3]])
    return output.getvalue().encode()


def test_expansion_jobs_public_artifacts_and_native_filters(cluster):
    workspace, recipient = 'expansion-' + uuid4().hex, 'reader-' + uuid4().hex
    with cluster['client'](workspace) as owner, cluster['client'](workspace, 18081) as second_api, \
            cluster['client'](recipient, 18081) as guest, cluster['client'](recipient) as stranger:
        guest.headers['Authorization'] = 'Bearer ' + cluster['token'](recipient, 'invited-reader')
        uploaded = wait(second_api, owner.post('/api/datasets', files={
            'file': ('expansion-population.csv', population_csv())}))
        dataset = uploaded['result']['dataset_id']
        assert second_api.get('/api/datasets/' + dataset).json()['rows'] == 10000

        chart_specs = {
            'ecdf': {'kind': 'ecdf', 'y': 'start', 'group': 'first', 'bins': 20},
            'mosaic': {'kind': 'mosaic', 'x': 'first', 'group': 'second'},
            'dumbbell': {'kind': 'dumbbell', 'x': 'first', 'y': 'start',
                         'secondary_y': 'end', 'aggregation': 'mean'},
            'candlestick': {'kind': 'candlestick', 'x': 'time', 'y': 'start',
                            'secondary_y': 'end', 'lower': 'low', 'upper': 'high',
                            'max_points': 64},
            'bland_altman': {'kind': 'bland_altman', 'x': 'start', 'y': 'end',
                             'max_points': 100},
            'bump': {'kind': 'bump', 'x': 'time', 'y': 'end', 'group': 'first',
                     'aggregation': 'mean', 'time_unit': 'hour'},
            'acf': {'kind': 'acf', 'x': 'time', 'y': 'end', 'acf_lags': 10,
                    'series_window_rows': 4096},
            'gantt': {'kind': 'gantt', 'x': 'time', 'y': 'finish_time',
                      'group': 'second', 'resource': 'first',
                      'filter_column': 'batch', 'filter_value': 'batch0'},
            'gantt-linked-bar': {'kind': 'bar', 'x': 'first', 'y': 'start',
                                 'aggregation': 'count'},
            'qq': {'kind': 'qq', 'y': 'end', 'group': 'first', 'max_points': 200},
            'network': {'kind': 'network', 'x': 'node_from', 'group': 'node_to',
                        'aggregation': 'count'},
        }
        charts = {}
        for name, config in chart_specs.items():
            charts[name] = wait(second_api, owner.post(
                f'/api/datasets/{dataset}/chart', json=config))['result']['value']
        assert charts['ecdf']['distribution']['valid_rows'] == 10000
        assert charts['ecdf']['distribution']['approximate']
        assert sum(row['count'] for row in charts['mosaic']['data']) == 10000
        assert sum(row['count'] for row in charts['dumbbell']['data']) == 10000
        assert len(charts['candlestick']['data']) == 64
        last_candle = charts['candlestick']['data'][-1]
        assert last_candle['open'] == 9999
        assert last_candle['close'] == pytest.approx(9999 + math.sin(9999 / 5))
        assert charts['candlestick']['ohlc']['roles']['open'] == 'start'
        assert charts['candlestick']['ohlc']['roles']['close'] == 'end'
        assert charts['bland_altman']['agreement']['valid_rows'] == 10000
        assert len(charts['bland_altman']['data']) == 100
        assert charts['bland_altman']['agreement']['derived_brush'] is False
        assert charts['bump']['bump']['eligible_rows'] == 10000
        assert charts['bump']['bump']['period_count'] == 3
        assert {row['rank'] for row in charts['bump']['data']} == {1, 2}
        assert charts['acf']['acf']['selected_rows'] == 4096
        assert charts['acf']['acf']['source_rows'] == 10000
        assert charts['acf']['selections'] == []
        assert len(charts['acf']['data']) == 11
        assert len(charts['gantt']['data']) == 1000
        assert len(charts['network']['nodes']) == 2
        assert len(charts['network']['data']) == 3
        assert any(edge['self_loop'] for edge in charts['network']['data'])

        fisher = wait(second_api, owner.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'fisher_exact', 'features': ['first', 'second']}))
        fisher_result = fisher['result']['analysis']
        assert fisher_result['used_rows'] == 10000
        assert fisher_result['inference']['p_value'] == 1
        assert fisher_result['inference']['effect_status'] == 'unavailable_budget'
        mixture = wait(owner, second_api.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'gaussian_mixture', 'features': ['start', 'end'],
            'hyperparameters': {'mixture_components': 2, 'covariance_type': 'diag', 'seed': 13}}))
        mixture_result = mixture['result']['analysis']
        model = mixture_result['mixture_model']
        assert model['components'] == 2 and sum(model['weights']) == pytest.approx(1)
        assert 0 < mixture_result['used_rows'] <= 10000
        assert mixture_result['plot']['x_label'].endswith('(standardized)')
        ks = wait(second_api, owner.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'ks_2samp', 'features': ['start'], 'group': 'first',
            'hyperparameters': {'ks_p_method': 'exact'}}))
        ks_receipt = ks['result']['analysis']['ks_test']
        assert ks_receipt['selected_rows'] == 10000
        assert [group['selected_rows'] for group in ks_receipt['group_counts']] == [5000, 5000]
        assert ks_receipt['requested_p_method'] == 'exact'
        assert ks_receipt['actual_p_method'] in {'exact', 'asymp'}
        if ks_receipt['actual_p_method'] == 'asymp':
            assert ks_receipt['fallback_reason']
        welch = wait(owner, second_api.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'welch_anova', 'features': ['start'], 'group': 'first'}))
        welch_receipt = welch['result']['analysis']['welch_test']
        assert welch_receipt['test_status'] == 'computed'
        assert welch_receipt['eligible_rows'] == 10000
        seasonal = wait(second_api, owner.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'seasonal_decompose', 'features': ['end'], 'order_column': 'time',
            'hyperparameters': {'seasonal_period': 16, 'series_window_rows': 4096}}))
        seasonal_receipt = seasonal['result']['analysis']['decomposition']
        assert seasonal_receipt['selected_rows'] == 4096
        assert seasonal_receipt['source_rows'] == 10000
        assert seasonal_receipt['edge_null_rows'] == 16
        hierarchical = wait(owner, second_api.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'agglomerative_clustering', 'features': ['start', 'end'],
            'hyperparameters': {'agglomerative_clusters': 3, 'seed': 13}}))
        hierarchical_receipt = hierarchical['result']['analysis']['agglomerative_model']
        assert hierarchical_receipt['fitted_rows'] == 2000
        bootstrap = wait(second_api, owner.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'bootstrap_mean_ci', 'features': ['start'], 'observation_unit': 'independent',
            'hyperparameters': {'bootstrap_resamples': 999, 'seed': 12}}))
        bootstrap_receipt = bootstrap['result']['analysis']['bootstrap_interval']
        assert bootstrap_receipt['estimate'] == pytest.approx(4999.5)
        assert bootstrap_receipt['selected_rows'] == 10000
        assert bootstrap_receipt['lower'] < bootstrap_receipt['estimate'] < bootstrap_receipt['upper']

        density = wait(owner, second_api.post(f'/api/datasets/{dataset}/analysis', json={
            'method': 'hdbscan', 'features': ['start', 'end'],
            'hyperparameters': {'hdbscan_min_cluster_size': 5, 'hdbscan_min_samples': 2}}))
        density_receipt = density['result']['analysis']['density_model']
        assert density_receipt['fitted_rows'] == 2000
        assert 0 <= density_receipt['noise_count'] <= 2000
        assert len(charts['qq']['data']) == 200

        widgets = [{'id': name, 'kind': 'chart', 'datasetId': dataset,
                    'config': {**config, 'title': name}, 'placed': True}
                   for name, config in chart_specs.items()]
        widgets.append({'id': 'gantt-linked-table', 'kind': 'table', 'datasetId': dataset,
                        'tableColumns': ['time', 'finish_time', 'first'], 'placed': True,
                        'config': {'title': 'Original selected task interval'}})
        for name, run in [('fisher', fisher), ('mixture', mixture), ('ks', ks),
                          ('welch', welch), ('seasonal', seasonal), ('hierarchical', hierarchical),
                          ('bootstrap', bootstrap), ('density', density)]:
            for view in (['summary', 'table'] if name in {'welch', 'bootstrap'} else ['summary', 'plot']):
                widgets.append({'id': f'{name}-{view}', 'kind': 'analysis', 'datasetId': dataset,
                                'runId': run['id'], 'view': view, 'tableIndex': 0, 'placed': True,
                                'config': {'kind': 'bar', 'title': name, 'x': 'start', 'y': 'end'}})
        board = uuid4().hex
        created = owner.put('/api/dashboards/' + board, json={'name': 'Expansion acceptance', 'widgets': widgets})
        assert created.status_code == 200, created.text
        invited = owner.put('/api/dashboards/' + board + '/guests', json={
            'workspace': recipient, 'subject': 'invited-reader'})
        assert invited.status_code == 200, invited.text
        grant = invited.json()['guests'][0]['id']
        shared_path = '/api/shared-dashboards/' + grant
        shared = guest.get(shared_path)
        assert shared.status_code == 200, shared.text
        assert len(shared.json()['widgets']) == 28
        assert stranger.get(shared_path).status_code == 404
        for private_path in [f'/api/datasets/{dataset}', f'/api/analysis-runs/{fisher["id"]}',
                             f'/api/analysis-runs/{mixture["id"]}', f'/api/analysis-runs/{ks["id"]}',
                             f'/api/analysis-runs/{welch["id"]}', f'/api/analysis-runs/{seasonal["id"]}',
                             f'/api/analysis-runs/{hierarchical["id"]}', f'/api/analysis-runs/{bootstrap["id"]}', f'/api/analysis-runs/{density["id"]}']:
            assert guest.get(private_path).status_code == 404

        for name in chart_specs:
            public_chart = wait(guest, guest.post(shared_path + f'/widgets/{name}/chart', json={}), shared=True)
            assert public_chart['result']['value']['data']
        filtered = wait(guest, guest.post(shared_path + '/widgets/ecdf/chart', json={
            'cross_filters': [{'column': 'start', 'operator': 'range', 'lower': 0, 'upper': 999}]}), shared=True)
        assert filtered['result']['value']['distribution']['valid_rows'] == 1000
        native_interval = charts['gantt']['selections'][0]['conditions']
        assert {item['column'] for item in native_interval} == {'time', 'finish_time', 'first', 'second'}
        linked_bar = wait(guest, guest.post(shared_path + '/widgets/gantt-linked-bar/chart', json={
            'cross_filters': native_interval}), shared=True)['result']['value']
        assert linked_bar['source_rows'] == 1
        assert sum(row['value'] for row in linked_bar['data']) == 1
        linked_table = wait(guest, guest.post(shared_path + '/widgets/gantt-linked-table/table', json={
            'filters': native_interval, 'limit': 20}), shared=True)['result']['value']
        assert linked_table['total_rows'] == 1 and len(linked_table['rows']) == 1
        assert set(linked_table['rows'][0]) == {'time', 'finish_time', 'first'}
        edge_index = next(index for index, edge in enumerate(charts['network']['data'])
                          if edge['source'] != edge['target'])
        edge_count = charts['network']['data'][edge_index]['count']
        native_edge = charts['network']['selections'][edge_index]['conditions']
        assert {condition['column'] for condition in native_edge} == {'node_from', 'node_to'}
        edge_bar = wait(guest, guest.post(shared_path + '/widgets/gantt-linked-bar/chart', json={
            'cross_filters': native_edge}), shared=True)['result']['value']
        assert edge_bar['source_rows'] == edge_count
        edge_table = wait(guest, guest.post(shared_path + '/widgets/gantt-linked-table/table', json={
            'filters': native_edge, 'limit': 20}), shared=True)['result']['value']
        assert edge_table['total_rows'] == edge_count and len(edge_table['rows']) == 20
        denied = guest.post(shared_path + '/widgets/ecdf/chart', json={
            'cross_filters': [{'column': 'private_note', 'operator': 'in',
                              'values': ['private-expansion-observation']}]})
        assert denied.status_code == 422
        for name in ['fisher', 'mixture', 'ks', 'welch', 'seasonal', 'hierarchical', 'bootstrap', 'density']:
            for view in (['summary', 'table'] if name in {'welch', 'bootstrap'} else ['summary', 'plot']):
                response = guest.get(shared_path + f'/widgets/{name}-{view}/analysis')
                assert response.status_code == 200, response.text
                result = response.json()['result']
                assert 'parameters' not in result and 'dataset_id' not in result
                if name == 'fisher':
                    assert result['inference']['effect_status'] == 'unavailable_budget'
                    assert result['inference']['p_value'] == 1
                elif name == 'mixture':
                    assert result['mixture_model']['components'] == 2
                    assert result['mixture_model']['fitted_rows'] == mixture_result['used_rows']
                    assert not {'weights', 'means_original', 'covariances_original',
                                'applied_parameters'} & result['mixture_model'].keys()
                    assert not {'center', 'scale'} & result['mixture_model'].get('scaler', {}).keys()
                elif name == 'ks':
                    assert result['ks_test'] == ks_receipt
                    assert 'ecdf_display' in result['ks_test']
                elif name == 'welch':
                    assert result['welch_test']['test_status'] == 'computed'
                    assert result['welch_test']['p_value'] == welch_receipt['p_value']
                    assert result['welch_test']['eligible_rows'] == 10000
                elif name == 'seasonal':
                    assert result['decomposition']['selected_rows'] == 4096
                    assert result['decomposition']['edge_null_rows'] == 16
                elif name == 'hierarchical':
                    assert result['agglomerative_model']['fitted_rows'] == 2000
                elif name == 'density':
                    assert result['density_model']['fitted_rows'] == 2000
                    assert result['density_model']['noise_count'] == density_receipt['noise_count']
                    assert 'settings' in result['density_model']
                    assert 'features' not in result['density_model']
                else:
                    selected_interval = (result['bootstrap_interval'] if view == 'summary'
                                         else result['tables'][0]['rows'][0])
                    for field in ('estimate', 'lower', 'upper'):
                        assert selected_interval[field] == bootstrap_receipt[field]
                    if view == 'table':
                        assert not {'estimate', 'lower', 'upper'} & result['bootstrap_interval'].keys()
                    assert 'bootstrap_distribution' not in result['bootstrap_interval']
                payload = json.dumps(result)
                assert 'private-expansion-observation' not in payload
                assert dataset not in payload and workspace not in payload
        assert owner.delete('/api/dashboards/' + board + '/guests/' + grant).status_code == 200
        assert guest.get(shared_path).status_code == 404
