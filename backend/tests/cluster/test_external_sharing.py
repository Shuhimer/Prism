"""External viewers see persisted widgets, never a source-workspace capability."""
from uuid import uuid4
import pytest
from ..support.sharing_scenarios import wait, exercise_external_sharing





def test_shared_filter_columns_follow_actual_selection_semantics():
    from app.cluster.shared_boards import selectable_columns
    widgets = [
        {'datasetId': 'one', 'config': {'kind': 'bar', 'x': 'category', 'y': 'hidden_value', 'group': 'unused_group'}},
        {'datasetId': 'one', 'config': {'kind': 'histogram', 'x': 'unused_x', 'y': 'measure'}},
        {'datasetId': 'one', 'config': {'kind': 'heatmap', 'x': 'unused_heatmap_x', 'y': 'unused_heatmap_y'}},
        {'datasetId': 'two', 'config': {'kind': 'scatter', 'x': 'other_x', 'y': 'other_y'}},
        {'datasetId': 'one', 'kind': 'analysis', 'config': {'kind': 'scatter', 'x': 'model_x', 'y': 'model_y'}},
    ]
    assert selectable_columns(widgets, 'one') == {'category': {'in'}, 'measure': {'range'}}


def test_external_widget_scope_filters_polling_and_revocation(cluster):
    exercise_external_sharing(cluster)


def test_external_shared_board_browser(cluster):
    import os
    import sys
    import subprocess
    from pathlib import Path
    if os.environ.get('PRISM_BROWSER_TESTS') != '1':
        pytest.skip('Optional Chromium external sharing checks')
    source_workspace, recipient_workspace = 'browser-src-' + uuid4().hex, 'browser-dest-' + uuid4().hex
    with cluster['client'](source_workspace) as owner:
        uploaded = wait(owner, owner.post('/api/datasets', files={'file': ('shared-ui.csv', b'category,value,second\nA,10,1\nA,20,2\nB,30,3\nB,40,4\n')}))
        dataset_id = uploaded['result']['dataset_id']
        board_id = uuid4().hex
        widgets = [{'id': uuid4().hex, 'datasetId': dataset_id, 'wide': False, 'config': {'kind': 'bar', 'title': title, 'x': 'category', 'y': column}} for title, column in (('Shared value', 'value'), ('Shared second', 'second'))]
        created = owner.put('/api/dashboards/' + board_id, json={'name': '외부 공유 브라우저', 'widgets': widgets})
        assert created.status_code == 200, created.text
        invited = owner.put('/api/dashboards/' + board_id + '/guests', json={'workspace': recipient_workspace, 'subject': 'external-browser'})
        assert invited.status_code == 200, invited.text
        grant_id = invited.json()['guests'][0]['id']
    # Browser uses a different workspace with no datasets of its own. Tokens are
    # test-only signatures and are not placed in URLs, CLI arguments or logs.
    environment = {**os.environ,
        'PRISM_TEST_OWNER_TOKEN': cluster['token'](source_workspace),
        'PRISM_TEST_GUEST_TOKEN': cluster['token'](recipient_workspace, 'external-browser'),
        'PRISM_TEST_SHARED_ID': grant_id,
        'PRISM_TEST_SOURCE_BOARD': board_id,
        'PRISM_TEST_SOURCE_DATASET': dataset_id,
        'PRISM_TEST_ARTIFACTS': str(cluster['directory']),
    }
    result = subprocess.run([sys.executable, str(Path(__file__).with_name('browser_shared.py'))], env=environment, text=True, capture_output=True, timeout=180)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)


def test_external_time_bucket_filter_reaches_owner_snapshot(cluster):
    owner_workspace,guest_workspace='time-owner-'+uuid4().hex,'time-guest-'+uuid4().hex
    with cluster['client'](owner_workspace) as owner,cluster['client'](guest_workspace) as guest:
        uploaded=wait(owner,owner.post('/api/datasets',files={'file':('times.csv',b'time,value,secret\n2025-01-01,10,alpha\n2025-01-02,20,beta\n2025-02-01,30,gamma\n')}))
        dataset=uploaded['result']['dataset_id'];board_id=uuid4().hex
        widgets=[{'id':'trend','kind':'chart','datasetId':dataset,'config':{'kind':'line','x':'time','y':'value','time_unit':'month'}},
                 {'id':'table','kind':'table','datasetId':dataset,'tableColumns':['value'],'config':{'kind':'bar','title':'Values'}}]
        response=owner.put('/api/dashboards/'+board_id,json={'name':'Temporal sharing','widgets':widgets})
        assert response.status_code==200,response.text
        response=owner.put(f'/api/dashboards/{board_id}/guests',json={'subject':'user','workspace':guest_workspace})
        assert response.status_code==200,response.text
        base='/api/shared-dashboards/'+response.json()['guests'][0]['id']
        result=wait(guest,guest.post(base+'/widgets/trend/chart',json={}),shared=True)['result']['value']
        conditions=result['selections'][0]['conditions']
        assert conditions[0]['operator']=='range' and conditions[0]['upper_inclusive'] is False
        filtered=wait(guest,guest.post(base+'/widgets/table/table',json={'filters':conditions}),shared=True)['result']['value']
        assert filtered['total_rows']==2
        assert guest.post(base+'/widgets/trend/chart',json={'cross_filters':[{'column':'secret','operator':'in','values':['alpha']}]}).status_code==422
