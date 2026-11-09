"""Actual assistant application and public scope for new diagnostic charts."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, storage
from app.cluster import shared_boards as shared
from app.main import app
from ..support.agent import configured, tool


@pytest.mark.parametrize('kind,view',[('missingness','patterns'),('missingness','co_missing'),('pacf',None)])
def test_actual_diagnostic_chart_apply_render_save_and_no_outgoing_roles(tmp_path,monkeypatch,configured,kind,view):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'joint-diagnostic-chart.sqlite3')
    frame=pd.DataFrame({'time':pd.date_range('2025-01-01',periods=12,freq='D',tz='America/New_York'),
        'measure':np.sin(np.arange(12))+.1*np.arange(12),'a':[None,'x','x',None]*3,
        'b':[1.,None,None,2.]*3,'all_missing':[None]*12})
    with TestClient(app) as client:
        dataset=storage.save('joint diagnostic source',frame)['id']
        config={'kind':'pacf','x':'time','y':'measure','pacf_lags':4,'series_window_rows':8} if kind=='pacf' else {
            'kind':'missingness','dimensions':['a','b','all_missing'],'missingness_view':view}
        config['title']='Conditional lags' if kind=='pacf' else 'Joint missingness'
        proposal={'type':'update_chart','dataset_id':dataset,'title':config['title'],
                  'reason':'Requested diagnostic purpose','charts':[config]}
        monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':[tool('apply_visualization',proposal)]})
        reply=agent.chat({'message':'Create this diagnostic chart.','apply_changes':True,
            'context':{'page':'builder','dataset_id':dataset,'chart':config}})
        assert len(reply['proposals'])==1 and reply['proposals'][0]['execution']=='apply'
        chart=reply['proposals'][0]['charts'][0]
        response=client.post(f'/api/datasets/{dataset}/chart',json=chart)
        assert response.status_code==200,response.text
        result=response.json()
        assert result['selections']==[]
        if kind=='missingness':
            assert result['missingness']['source_rows']==12 and result['missingness']['view']==view
        else:
            assert result['pacf']['selected_rows']==8 and result['pacf']['effective_lags']==4
            assert result['pacf']['cohort']['source_rows']==12
        widget={'id':'diagnostic-chart','datasetId':dataset,'config':chart}
        saved=client.put('/api/dashboards/joint-diagnostic',json={'name':'Diagnostic charts','widgets':[widget]})
        assert saved.status_code==200,saved.text
        restored=next(board for board in client.get('/api/dashboards').json() if board['id']=='joint-diagnostic')
        assert restored['widgets'][0]['config']['kind']==kind
        columns={column['name']:column['dtype'] for column in storage.get(dataset)['columns']}
        assert shared.selectable_columns([widget],dataset,columns)=={}
        result['provenance']={'dataset_id':dataset,'sql':'private full source SQL'}
        public=shared.scoped_job({'id':'chart-job','kind':'chart','status':'succeeded','created_at':'','updated_at':'',
            'error':None,'result':{'value':result}},'grant')['result']['value']
        assert public[kind]==result[kind] and dataset not in json.dumps(public)
        assert 'private full source SQL' not in json.dumps(public)
