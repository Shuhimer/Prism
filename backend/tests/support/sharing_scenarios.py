"""Reusable real-cluster sharing scenarios, independent of pytest collection.

Called by focused authorization tests and complete browser audit rounds. The
poller also supports scoped external-view job URLs without raw job capability.
"""
import json
import time
from uuid import uuid4


def wait(client, response, shared=False):
    assert response.status_code == 202, response.text
    job = response.json()
    deadline = time.monotonic() + 60
    while job['status'] not in {'succeeded', 'failed', 'cancelled'}:
        assert time.monotonic() < deadline, job
        time.sleep(.15)
        path = '/api' + job['poll_url'] if shared else '/api/jobs/' + job['id']
        reply = client.get(path)
        assert reply.status_code == 200, reply.text
        job = reply.json()
    assert job['status'] == 'succeeded', job
    return job



def exercise_board_authorization(cluster):
    workspace = 'sharing-' + uuid4().hex
    identifier = uuid4().hex
    with cluster['client'](workspace) as owner, cluster['client'](workspace, 18081) as viewer, cluster['client']('other-' + workspace) as outsider:
        viewer.headers['Authorization'] = 'Bearer ' + cluster['token'](workspace, 'viewer')
        path = '/api/dashboards/' + identifier
        created = owner.put(path, json={'name': 'Private board', 'widgets': []})
        assert created.status_code == 200, created.text
        board = created.json()
        assert board['role'] == 'owner'
        assert viewer.get(path).status_code == 404
        assert identifier not in [b['id'] for b in viewer.get('/api/dashboards').json()]
        assert outsider.get(path).status_code == 404
        assert owner.put(path + '/members', json={'subject': 'viewer', 'role': 'viewer'}).status_code == 200
        assert viewer.get(path).json()['role'] == 'viewer'
        edit = {'name': 'Unapproved', 'widgets': [], 'revision': board['revision']}
        assert viewer.put(path, json=edit).status_code == 403
        assert viewer.put(path + '/members', json={'subject': 'third', 'role': 'editor'}).status_code == 403
        assert viewer.put(path + '/sharing', json={'visibility': 'workspace'}).status_code == 403
        assert owner.put(path + '/members', json={'subject': 'viewer', 'role': 'editor'}).status_code == 200
        updated = viewer.put(path, json=edit)
        assert updated.status_code == 200, updated.text
        # Last editor is not promoted to owner.
        assert viewer.get(path + '/sharing').status_code == 403
        assert owner.get(path + '/sharing').json()['owner'] == 'user'
        revoked = owner.request('DELETE', path + '/members', json={'subject': 'viewer'})
        assert revoked.status_code == 200, revoked.text
        assert viewer.get(path).status_code == 404
        edit['revision'] = updated.json()['revision']
        assert viewer.put(path, json=edit).status_code == 404
        assert outsider.put(path + '/members', json={'subject': 'viewer', 'role': 'editor'}).status_code == 404
        assert owner.put(path + '/sharing', json={'visibility': 'workspace'}).status_code == 200
        assert viewer.get(path).json()['role'] == 'editor'



def exercise_external_sharing(cluster):
    source_workspace, recipient_workspace = 'src-' + uuid4().hex, 'dest-' + uuid4().hex
    with cluster['client'](source_workspace) as owner, cluster['client'](recipient_workspace, 18081) as guest, cluster['client'](recipient_workspace) as wrong_subject:
        guest.headers['Authorization'] = 'Bearer ' + cluster['token'](recipient_workspace, 'invited-user')
        uploaded = wait(owner, owner.post('/api/datasets', files={'file': ('shared.csv', b'category,value,second,secret\nA,10,1,s1\nA,20,2,s2\nB,30,3,s3\nB,40,4,s4\n')}))
        dataset_id = uploaded['result']['dataset_id']
        analysis = wait(owner, owner.post(f'/api/datasets/{dataset_id}/analysis', json={'method': 'descriptive', 'features': ['value', 'second']}))
        run_id = analysis['id']
        board_id, chart_id, analysis_id, table_id = uuid4().hex, uuid4().hex, uuid4().hex, uuid4().hex
        path = '/api/dashboards/' + board_id
        widgets = [
            {'id': chart_id, 'datasetId': dataset_id, 'wide': False, 'config': {'kind': 'bar', 'x': 'category', 'y': 'value', 'title': 'Allowed chart', 'filter_column': 'category', 'filter_op': 'eq', 'filter_value': 'A'}},
            {'id': analysis_id, 'kind': 'analysis', 'datasetId': dataset_id, 'runId': run_id, 'view': 'table', 'tableIndex': 0, 'wide': True, 'config': {'kind': 'bar', 'title': 'Selected statistics', 'x': 'value', 'y': 'second'}},
            {'id': table_id, 'kind': 'table', 'datasetId': dataset_id, 'tableColumns': ['category', 'value'], 'config': {'title':'Selected rows'}, 'placed': True},
            {'id': uuid4().hex, 'kind': 'text', 'content': 'Draft note', 'placed': False},
        ]
        created = owner.put(path, json={'name': 'External view', 'widgets': widgets})
        assert created.status_code == 200, created.text
        invited = owner.put(path + '/guests', json={'workspace': recipient_workspace, 'subject': 'invited-user'})
        assert invited.status_code == 200, invited.text
        grant = invited.json()['guests'][0]
        share_path = '/api/shared-dashboards/' + grant['id']
        from urllib.parse import parse_qs,urlsplit
        shared_url=urlsplit(grant['url'])
        assert shared_url.path=='/'
        assert parse_qs(shared_url.query)=={'shared':[grant['id']],'workspace':[recipient_workspace]}
        assert wrong_subject.get(share_path).status_code == 404
        assert wrong_subject.get('/api/shared-dashboards').json() == []
        shared = guest.get(share_path)
        assert shared.status_code == 200, shared.text
        board = shared.json()
        assert board['role'] == 'viewer' and board['shared'] is True
        assert board['id'] == grant['id'] and len(board['widgets']) == 3
        serialized = json.dumps(board)
        assert dataset_id not in serialized and run_id not in serialized and source_workspace not in serialized
        assert 's1' not in serialized and 'runId' not in serialized
        assert board['widgets'][0]['datasetId'] == board['widgets'][1]['datasetId'] == board['widgets'][2]['datasetId']
        assert 'Draft note' not in serialized
        assert guest.get('/api/shared-dashboards').json() == [board]
        for raw_path in (f'/api/datasets/{dataset_id}', f'/api/datasets/{dataset_id}/export', f'/api/jobs/{run_id}', f'/api/analysis-runs/{run_id}'):
            assert guest.get(raw_path).status_code == 404, raw_path
        assert guest.put(path, json={'name': 'Denied', 'widgets': widgets, 'revision': 1}).status_code == 404
        chart_path = share_path + '/widgets/' + chart_id + '/chart'
        assert guest.post(chart_path, json={'identifier': dataset_id, 'spec': {}}).status_code == 422
        assert guest.post(chart_path, json={'cross_filters': [{'column': 'secret', 'operator': 'in', 'values': ['s1']}]}).status_code == 422
        rendered = wait(guest, guest.post(chart_path, json={}), shared=True)
        assert rendered['result']['value']['data'] == [{'label': 'A', 'value': 30.0}]
        assert guest.get('/api/jobs/' + rendered['id']).status_code == 404
        assert guest.get(share_path + '/jobs/' + run_id).status_code == 404
        # A recipient filter may narrow, but never remove the saved source filter.
        filtered = wait(guest, guest.post(chart_path, json={'cross_filters': [{'column': 'category', 'operator': 'in', 'values': ['B']}]}), shared=True)
        assert filtered['result']['value']['empty'] is True
        table_path = share_path + '/widgets/' + table_id + '/table'
        assert guest.post(table_path, json={'columns':['secret']}).status_code == 422
        assert guest.post(table_path, json={'filters':[{'column':'secret','operator':'in','values':['s1']}]}).status_code == 422
        table_result = wait(guest, guest.post(table_path, json={'filters':[{'column':'category','operator':'in','values':['A']}],'limit':20}), shared=True)['result']['value']
        assert table_result['columns'] == ['category', 'value']
        assert table_result['total_rows'] == 2 and len(table_result['rows']) == 2
        assert all(set(row) == {'category', 'value'} for row in table_result['rows'])
        assert guest.post(table_path, json={'sort':{'column':'secret'}}).status_code == 422
        assert guest.post(table_path, json={'table_filters':[{'column':'secret','operator':'contains','value':'s'}]}).status_code == 422
        sorted_table = wait(guest, guest.post(table_path, json={'table_filters':[{'column':'value','operator':'gt','value':'15'}], 'sort':{'column':'value','direction':'desc'}, 'limit':1}), shared=True)['result']['value']
        assert sorted_table['rows'] == [{'category':'B','value':40}]
        assert sorted_table['total_rows'] == 3
        selected = guest.get(share_path + '/widgets/' + analysis_id + '/analysis')
        assert selected.status_code == 200, selected.text
        result = selected.json()['result']
        assert len(result['tables']) == 1
        assert result['tables'][0] == analysis['result']['analysis']['tables'][0]
        assert 'dataset_id' not in result and 'provenance' not in result and 'parameters' not in result and 'artifacts' not in result
        # Removing/changing a widget invalidates previously queued/read results.
        update = owner.put(path, json={'name': 'External view v2', 'widgets': widgets, 'revision': 1})
        assert update.status_code == 200, update.text
        assert guest.get('/api' + rendered['poll_url']).status_code == 404
        next_job = guest.post(chart_path, json={})
        assert next_job.status_code == 202, next_job.text
        revoke = owner.delete(path + '/guests/' + grant['id'])
        assert revoke.status_code == 200, revoke.text
        assert guest.get('/api/shared-dashboards').json() == []
        for endpoint in (share_path, share_path + '/widgets/' + analysis_id + '/analysis', '/api' + next_job.json()['poll_url']):
            assert guest.get(endpoint).status_code == 404
        assert guest.post(chart_path, json={}).status_code == 404
        assert guest.post('/api' + next_job.json()['cancel_url']).status_code == 404
