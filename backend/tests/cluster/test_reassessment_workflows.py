"""Real queued computation and selected-only guest artifacts for reassessment."""
import csv
import io
import json
from uuid import uuid4

from ..support.sharing_scenarios import wait


def source_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['group', 'x', 'z', 'constant', 'lower', 'upper', 'binary', 'duration', 'event', 'private_note'])
    for i in range(36):
        group = ['A', 'B', 'C'][i // 12]
        x = i / 3 + 1 if group != 'C' else None
        z = (i * 7 % 17) / 4 + i / 20
        writer.writerow([group, x, z, 7, x - 1 if x is not None else None,
                         x + 1 if x is not None else None, 'event' if i % 2 else 'no_event',
                         i // 2 + 1, int(i % 3 != 0), 'reassessment-private-source-value'])
    return output.getvalue().encode()


def test_reassessment_real_jobs_private_sources_and_selected_guest_results(cluster):
    workspace, recipient = 'reassessment-' + uuid4().hex, 'reader-' + uuid4().hex
    with cluster['client'](workspace) as owner, cluster['client'](workspace, 18081) as other, \
            cluster['client'](recipient, 18081) as guest:
        guest.headers['Authorization'] = 'Bearer ' + cluster['token'](recipient, 'reassessment-reader')
        uploaded = wait(other, owner.post('/api/datasets', files={'file': ('review.csv', source_csv())}))
        dataset = uploaded['result']['dataset_id']
        forest = {'kind': 'forest', 'x': 'group', 'y': 'x', 'lower': 'lower', 'upper': 'upper',
                  'forest_reference': 0, 'title': 'Supplied intervals'}
        chart = wait(other, owner.post(f'/api/datasets/{dataset}/chart', json=forest))['result']['value']
        assert chart['source_rows'] == 36 and len(chart['data']) == 24
        assert len(chart['selections']) == 24
        configs = {
            'contrasts': {'method': 'welch_anova', 'features': ['x', 'z', 'constant'], 'group': 'group',
                          'welch_contrasts': 'all_pairs', 'confidence_level': .9},
            'classifier': {'method': 'logistic_classification', 'features': ['z'], 'target': 'binary',
                           'classification_positive_class': 'event'},
            'survival': {'method': 'kaplan_meier', 'features': [], 'target': 'duration', 'event_column': 'event'},
            'pca': {'method': 'pca', 'features': ['z'], 'hyperparameters': {'pca_components': 1}},
        }
        jobs, results = {}, {}
        for name, config in configs.items():
            job = wait(other, owner.post(f'/api/datasets/{dataset}/analysis', json={
                **config, 'observation_unit': 'independent', 'execution_mode': 'exact'}))
            jobs[name], results[name] = job, job['result']['analysis']
        receipt = results['contrasts']['welch_contrasts']
        assert receipt['requested_comparisons'] == 9 and receipt['available_p_values'] == 4
        table_index = next(i for i, table in enumerate(results['contrasts']['tables'])
                           if table['title'] == 'Welch pairwise contrasts')
        assert len(results['contrasts']['tables'][table_index]['rows']) == 9
        assert results['classifier']['diagnostics']['reliability']['status'] == 'available'
        assert results['classifier']['parameters']['classification_positive_class'] == 'event'
        assert results['survival']['plot']['step'] == 'end'
        assert results['pca']['projection']['y_display_only'] is True
        widgets = [{'id': 'forest', 'kind': 'chart', 'datasetId': dataset, 'config': forest}]
        for name, view in [('contrasts', 'table'), ('classifier', 'plot'), ('survival', 'plot'), ('pca', 'plot')]:
            widgets.append({'id': name, 'kind': 'analysis', 'datasetId': dataset, 'runId': jobs[name]['id'],
                            'view': view, 'tableIndex': table_index if name == 'contrasts' else 0,
                            **({'diagnosticKey': 'reliability'} if name == 'classifier' else {}),
                            'config': {'kind': 'bar', 'title': name}})
        board = 'reassessment-' + uuid4().hex
        saved = owner.put('/api/dashboards/' + board, json={'name': 'Reviewed workflows', 'widgets': widgets})
        assert saved.status_code == 200, saved.text
        invited = owner.put('/api/dashboards/' + board + '/guests', json={
            'workspace': recipient, 'subject': 'reassessment-reader'})
        assert invited.status_code == 200, invited.text
        grant = invited.json()['guests'][0]['id']
        shared = '/api/shared-dashboards/' + grant
        value = wait(guest, guest.post(shared + '/widgets/forest/chart', json={}), shared=True)['result']['value']
        assert value['source_rows'] == 36 and len(value['data']) == 24
        for name in configs:
            response = guest.get(shared + f'/widgets/{name}/analysis')
            assert response.status_code == 200, response.text
            public = response.json()['result']
            assert not {'parameters', 'dataset_id', 'simulation', 'diagnostics'} & public.keys()
            if name == 'contrasts':
                assert len(public['tables']) == 1 and len(public['tables'][0]['rows']) == 9
            else:
                assert public['plot']
            encoded = json.dumps(public, allow_nan=False)
            assert dataset not in encoded and workspace not in encoded
            assert 'reassessment-private-source-value' not in encoded
            assert guest.get('/api/analysis-runs/' + jobs[name]['id']).status_code == 404
        assert guest.get('/api/datasets/' + dataset).status_code == 404
        revoked = owner.delete('/api/dashboards/' + board + '/guests/' + grant)
        assert revoked.status_code == 200, revoked.text
        assert guest.get(shared + '/widgets/contrasts/analysis').status_code == 404
