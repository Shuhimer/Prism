"""Actual saved inference/residual artifacts preserve applied science and scope."""
import copy
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent, sql_analysis, storage
from app.cluster import shared_boards as shared
from app.main import app
from ..support.analysis_jobs import complete
from ..support.agent import configured, request, tool


def sharing(monkeypatch,job,widget):
    board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
    monkeypatch.setattr(shared,'cluster_only',lambda:None)
    monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
    monkeypatch.setattr(shared,'access',lambda *args,**kwargs:board)
    monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:job)


@pytest.mark.parametrize('method',['regression','ridge'])
def test_actual_residual_views_saved_public_raw_units_and_aggregate_agent(tmp_path,monkeypatch,method):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'residual-artifacts.sqlite3')
    x=np.linspace(0,10,300);rng=np.random.default_rng(37)
    with TestClient(app) as client:
        dataset=storage.save('evaluation residual source',pd.DataFrame({'x':x,'hidden_predictor':rng.normal(size=300),
            'target':3*x+rng.normal(size=300)}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':method,'features':['x','hidden_predictor'],'target':'target','observation_unit':'independent'}))
        source=job['result']['analysis'];original=copy.deepcopy(source)
        keys=('residual_vs_fitted','residual_distribution','residual_qq')
        assert set(source['diagnostics'])==set(keys)
        assert source['evaluation']['evaluation_id']
        for component in source['diagnostics'].values():
            assert component['status']=='available',component
            assert component['evaluation']['evaluation_id']==source['evaluation']['evaluation_id']
            assert component['receipt']['evaluation_rows']==source['evaluation']['test_rows']
        widget={'id':'residual','kind':'analysis','datasetId':dataset,'runId':job['id'],'diagnosticKey':'residual_qq',
                'view':'plot','config':{'kind':'bar','title':'Residual QQ'}}
        saved=client.put('/api/dashboards/residual-board',json={'name':'Residual model check','widgets':[widget]})
        assert saved.status_code==200,saved.text
        def no_refit(*args,**kwargs):pytest.fail('Reading selected diagnostics cannot refit')
        monkeypatch.setattr(sql_analysis,'run',no_refit)
        sharing(monkeypatch,job,widget)
        actual_get=agent.jobs.get
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        for key in keys:
            widget['diagnosticKey']=key
            for view in ('plot','table','summary'):
                widget['view']=view
                response=client.get('/api/shared-dashboards/grant/widgets/residual/analysis')
                assert response.status_code==200,response.text
                public=response.json()['result']
                assert public['diagnostic_key']==key and 'diagnostics' not in public
                assert public['diagnostic_receipt']['residual_definition']=='actual - prediction'
                assert 'hidden_predictor' not in json.dumps(public) and dataset not in json.dumps(public)
                if view=='plot' and key=='residual_qq':
                    assert public['plot']['qq']['derived_residual']
                    assert public['plot']['qq']['groups'][0]['group_key']
                    assert public['plot']['qq']['reference_segments'] and public['plot']['data'][0]['group_key']
                if view=='plot' and key=='residual_vs_fitted':
                    assert {'actual_text','predicted_text','residual_text','residual_coordinate_status'}<=set(public['plot']['data'][0])
            summary=agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'],diagnostic_key=key))
            assert 'plot' not in summary and 'simulation' not in summary
            assert summary['evaluation']['evaluation_id']==source['evaluation']['evaluation_id']
            if key=='residual_qq':
                quantiles=next(table for table in summary['tables'] if table['title']=='Residual quantiles')
                assert len(quantiles['rows'])==5 and 'value_text' in quantiles['columns']
        monkeypatch.setattr(agent.jobs,'get',actual_get)
        assert client.get('/api/analysis-runs/'+job['id']).json()['result']==original


@pytest.mark.parametrize('method',['onesample_t','paired_t','ttest','hotelling'])
def test_actual_inference_applied_parameters_safe_agent_public(tmp_path,monkeypatch,configured,method):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'inference-evidence.sqlite3')
    rng=np.random.default_rng(17)
    frame=pd.DataFrame({'x':rng.normal(2,1,80),'z':rng.normal(100,3,80),'group':['A']*40+['B']*40})
    config={'method':method,'features':['x','z'] if method in {'paired_t','hotelling'} else ['x'],
            'confidence_level':.9,'group':'group' if method=='ttest' else ''}
    if method=='hotelling':config['null_mean_by_feature']={'x':2.,'z':100.}
    with TestClient(app) as client:
        dataset=storage.save('named inference source',frame)['id']
        captured={}
        def provider(messages,tools,deadline):
            receipts=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not receipts:return {'tool_calls':[tool('run_analysis',{'dataset_id':dataset,'config':config},'run')]}
            captured['submitted']=receipts[-1];return {'content':'Submitted the requested confidence/reference hypothesis.'}
        monkeypatch.setattr(agent,'provider',provider)
        agent.chat(request(dataset))
        assert captured['submitted'].get('id'),captured
        job=complete(client,captured['submitted']['id'])
        source=job['result']['analysis'];original=copy.deepcopy(source)
        widget={'id':'inference','kind':'analysis','datasetId':dataset,'runId':job['id'],'view':'summary',
                'config':{'kind':'bar','title':'Inference'}}
        sharing(monkeypatch,job,widget)
        actual_get=agent.jobs.get
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        summary=agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
        if method=='hotelling':
            assert summary['hotelling']['null_source']=='feature_mapping'
            assert [row['reference_mean'] for row in summary['hotelling']['features']]==[2.,100.]
            source['hotelling']['covariance']=['private matrix']
            source['hotelling']['features'][0]['row_ids']=['private matrix']
        else:
            receipt=summary['mean_inference']
            assert receipt['confidence_level']==.9 and receipt['coverage']=='pointwise'
            assert receipt['ci_lower_status']=='finite' and receipt['ci_upper_status']=='finite'
            assert summary['tables'][0]['title']=='Mean inference'
            source['mean_inference']['row_keys']=['private matrix']
            if method=='paired_t':assert receipt['first_feature']=='x' and receipt['second_feature']=='z'
            if method=='ttest':assert receipt['first_group']=='A' and receipt['second_group']=='B'
        response=client.get('/api/shared-dashboards/grant/widgets/inference/analysis')
        assert response.status_code==200,response.text
        public=response.json()['result']
        assert 'private matrix' not in json.dumps(public) and dataset not in json.dumps(public)
        if method=='hotelling':assert 'features' not in public['hotelling']
        else:assert public['mean_inference']['confidence_level']==.9
        widget.update(view='table',tableIndex=next(i for i,table in enumerate(source['tables']) if
            table['title'] in {'Mean inference','Hotelling named reference'}))
        source['tables'][widget['tableIndex']]['columns'].append('row_ids')
        source['tables'][widget['tableIndex']]['rows'][0]['row_ids']='private matrix'
        table=client.get('/api/shared-dashboards/grant/widgets/inference/analysis')
        assert table.status_code==200 and 'private matrix' not in table.text,table.text
        monkeypatch.setattr(agent.jobs,'get',actual_get)
        assert client.get('/api/analysis-runs/'+job['id']).json()['result']==original
