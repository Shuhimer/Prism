"""Actual typed chart application and safe descriptive-analysis scope evidence."""
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent,execution,storage
from app.cluster import shared_boards as shared
from app.main import app
from app.query_models import TableQuery
from ..support.agent import configured,request,tool
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('method,n',[('ecdf',1),('qq',1),('ecdf',5001)])
def test_distribution_scope_agent_public_summary_has_no_raw_plot_arrays(tmp_path,monkeypatch,method,n):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'distribution-scope.sqlite3')
    with TestClient(app) as client:
        dataset=storage.save('descriptive cohort',pd.DataFrame({'x':np.arange(n,dtype=float)+7}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':method,'features':['x'],'execution_mode':'exact'}))
        source=job['result']['analysis'];receipt=source['distribution_diagnostic']
        assert receipt['selected_rows']==receipt['source_rows']==n
        if n==5001:assert receipt['approximate'] and receipt['display_mode']=='binned'
        else:assert receipt['constant_or_singleton']
        receipt['raw_values']=['private original values']
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        summary=agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
        assert summary['distribution_diagnostic']['selected_rows']==n
        assert summary['tables'][0]['title']=='Descriptive distribution scope'
        assert len(summary['tables'][0]['rows'])==1 and 'plot' not in summary
        assert 'private original values' not in json.dumps(summary)
        widget={'id':'distribution','kind':'analysis','datasetId':dataset,'runId':job['id'],'view':'summary',
                'config':{'kind':'bar','title':'Distribution scope'}}
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *args,**kwargs:board);monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:job)
        response=client.get('/api/shared-dashboards/grant/widgets/distribution/analysis')
        assert response.status_code==200,response.text
        public=response.json()['result']
        assert public['distribution_diagnostic']['selected_rows']==n and public['plot'] is None
        assert public['tables'][0]['title']=='Descriptive distribution scope'
        assert 'private original values' not in response.text and dataset not in response.text


def test_actual_forest_agent_apply_save_and_native_duplicate_tuple_shared_replay(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'forest-agent.sqlite3')
    with TestClient(app) as client:
        dataset=storage.save('reported estimates',pd.DataFrame({'label':['same','same','same',None],
            'estimate':[1.1,1.1,1.5,1.7],'lower':[.9,.9,1.,1.2],'upper':[1.2,1.2,1.3,1.9]}))['id']
        config={'kind':'forest','x':'label','y':'estimate','lower':'lower','upper':'upper','forest_reference':1,'title':'Reported intervals'}
        proposal={'type':'update_chart','dataset_id':dataset,'title':'Reported intervals','reason':'Preserve supplied rows','charts':[config]}
        monkeypatch.setattr(agent,'provider',lambda *args:{'tool_calls':[tool('apply_visualization',proposal)]})
        reply=agent.chat({'message':'Create a reported-estimate interval view.','apply_changes':True,
            'context':{'page':'builder','dataset_id':dataset,'chart':config}})
        assert len(reply['proposals'])==1 and reply['proposals'][0]['execution']=='apply'
        chart=reply['proposals'][0]['charts'][0]
        rendered=client.post(f'/api/datasets/{dataset}/chart',json=chart)
        assert rendered.status_code==200,rendered.text
        result=rendered.json();assert len(result['data'])==4 and result['forest']['reference_value']==1
        assert result['forest']['valid_rows']==4 and not result['forest']['brush']
        assert len({row['lane'] for row in result['data']})==4
        index=next(i for i,row in enumerate(result['data']) if row['matching_tuple_rows']==2)
        predicates=result['selections'][index]['conditions']
        assert {predicate['column'] for predicate in predicates}=={'label','estimate','lower','upper'}
        assert all(predicate['operator']=='in' for predicate in predicates)
        widget={'id':'forest','datasetId':dataset,'config':chart}
        saved=client.put('/api/dashboards/reported-intervals',json={'name':'Reported intervals','widgets':[widget]})
        assert saved.status_code==200,saved.text
        columns={column['name']:column['dtype'] for column in storage.get(dataset)['columns']}
        roles=shared.selectable_columns([widget],dataset,columns)
        assert roles=={name:{'in'} for name in ('label','estimate','lower','upper')}
        rows={'id':'rows','kind':'table','datasetId':dataset,'tableColumns':['label','estimate','lower','upper']}
        board={'grant_id':'grant','owner_subject':'local','workspace':'local','revision':1,'widgets':[widget,rows]}
        class Connection:
            def execute(self,*args,**kwargs):return None
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(Connection()))
        monkeypatch.setattr(shared,'access',lambda *args,**kwargs:board)
        monkeypatch.setattr(shared,'board_selection_columns',lambda *args:roles)
        def submit(kind,payload,**kwargs):
            assert kind=='query'
            value=execution.query(payload['identifier'],TableQuery(**payload['spec']))
            return {'id':'forest-tuples','kind':kind,'status':'succeeded','created_at':'','updated_at':'','error':None,'result':{'value':value}}
        monkeypatch.setattr(shared.repository,'submit',submit)
        replay=client.post('/api/shared-dashboards/grant/widgets/rows/table',json={'filters':predicates})
        assert replay.status_code==202 and len(replay.json()['result']['value']['rows'])==2,replay.text
        denied=client.post('/api/shared-dashboards/grant/widgets/rows/table',json={'filters':[
            {'column':'estimate','operator':'range','lower':0,'upper':2}]})
        assert denied.status_code==422,denied.text
        result['provenance']={'dataset_id':dataset,'sql':'private query'}
        public=shared.scoped_job({'id':'forest','kind':'chart','status':'succeeded','created_at':'','updated_at':'','error':None,
            'result':{'value':result}},'grant')['result']['value']
        assert public['forest']==result['forest'] and dataset not in json.dumps(public)
