"""Saved/public diagnostics are strict immutable selected artifacts."""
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


def test_saved_classifier_diagnostic_selection_public_scope_and_no_refit(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'diagnostic-public.sqlite3')
    rng=np.random.default_rng(8);frame=pd.DataFrame({'visible':rng.normal(size=120),'hidden_predictor':rng.normal(size=120)})
    frame['target']=np.where(frame.visible>0,'Y','N')
    with TestClient(app) as client:
        dataset=storage.save('private diagnostic source',frame)['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['visible','hidden_predictor'],'target':'target'}))
        original=copy.deepcopy(job['result']['analysis'])
        widget={'id':'diagnostic','kind':'analysis','datasetId':dataset,'runId':job['id'],'diagnosticKey':'reliability',
                'view':'plot','config':{'kind':'bar','title':'Saved reliability'}}
        saved=client.put('/api/dashboards/diagnostic-board',json={'name':'Diagnostic snapshots','widgets':[widget]})
        assert saved.status_code==200,saved.text
        restored=next(board for board in client.get('/api/dashboards').json() if board['id']=='diagnostic-board')
        assert restored['widgets'][0]['diagnosticKey']=='reliability'
        def no_refit(*args,**kwargs):pytest.fail('Diagnostic selection cannot rerun the model')
        monkeypatch.setattr(sql_analysis,'run',no_refit)
        for key in ('reliability','precision_recall','roc'):
            widget['diagnosticKey']=key
            saved=client.put('/api/dashboards/diagnostic-board',json={
                'name':'Diagnostic snapshots','widgets':[widget],'revision':saved.json()['revision']})
            assert saved.status_code==200,saved.text
        assert client.get('/api/analysis-runs/'+job['id']).json()['result']==original
        for key in ('unknown','residual_qq'):
            invalid=client.put('/api/dashboards/invalid-diagnostic',json={
                'name':'Invalid selection','widgets':[{**widget,'diagnosticKey':key}]})
            assert invalid.status_code==422,invalid.text
        invalid_table=client.put('/api/dashboards/invalid-diagnostic',json={'name':'Invalid table',
            'widgets':[{**widget,'view':'table','tableIndex':1}]})
        assert invalid_table.status_code==422,invalid_table.text
        invalid_chart=client.put('/api/dashboards/invalid-diagnostic',json={'name':'Invalid chart',
            'widgets':[{**widget,'kind':'chart'}]})
        assert invalid_chart.status_code==422,invalid_chart.text
        for alias in ('diagnostic_key','plot_variant','plotVariant'):
            stale={key:value for key,value in widget.items() if key!='diagnosticKey'}
            stale[alias]='roc'
            rejected=client.put('/api/dashboards/invalid-diagnostic',json={'name':'Wrong selector spelling','widgets':[stale]})
            assert rejected.status_code==422,rejected.text
        proposal=agent.validate_proposal(agent.Proposal(type='dashboard',dataset_id=dataset,title='Diagnostics',reason='Use the selected saved artifact',
            analysis_widgets=[agent.AnalysisWidget(job_id=job['id'],title='ROC',view='plot',diagnostic_key='roc')]),
            agent.ScreenContext(page='dashboard',dataset_id=dataset))
        assert proposal['analysis_widgets'][0]['diagnostic_key']=='roc'
        source=job['result']['analysis']
        for component in source['diagnostics'].values():
            component['receipt']['private_predictions']=['secret source rows']
            component['evaluation']['source_membership']=['secret source rows']
            component['plot']['data'][0]['source_row']='secret source rows'
            component['tables'][0]['columns'].append('private_prediction')
            component['tables'][0]['rows'][0]['private_prediction']='secret source rows'
        source['diagnostics']['residual_qq']={'status':'available','plot':{'data':['secret sibling view']}}
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        assert 'residual_qq' not in {item['key'] for item in agent.analysis_result(
            agent.AnalysisResultTool(job_id=job['id']))['available_diagnostics']}
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as cross_method:
            agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'],diagnostic_key='residual_qq'))
        assert cross_method.value.status_code==422
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None)
        monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *args,**kwargs:board)
        monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:job)
        for key in ('reliability','precision_recall','roc'):
            for view in ('summary','plot','table'):
                widget.update(diagnosticKey=key,view=view,tableIndex=0)
                response=client.get('/api/shared-dashboards/grant/widgets/diagnostic/analysis')
                assert response.status_code==200,response.text
                public=response.json()['result']
                assert public['diagnostic_key']==key and public['diagnostic_receipt']['positive_class']=='Y'
                assert public['evaluation']['test_rows']==original['evaluation']['test_rows']
                wire=json.dumps(public)
                assert 'secret' not in wire and 'hidden_predictor' not in wire and dataset not in wire
                assert 'diagnostics' not in public and 'simulation' not in public
                assert bool(public['plot'])==(view=='plot') and bool(public['tables'])==(view=='table')
        widget['diagnosticKey']='missing-historical-key'
        rejected=client.get('/api/shared-dashboards/grant/widgets/diagnostic/analysis')
        assert rejected.status_code==422,rejected.text
        widget['diagnosticKey']='residual_qq'
        rejected=client.get('/api/shared-dashboards/grant/widgets/diagnostic/analysis')
        assert rejected.status_code==422 and 'method' in rejected.text.lower(),rejected.text
        widget.pop('diagnosticKey')
        widget['plot_variant']='roc'
        rejected=client.get('/api/shared-dashboards/grant/widgets/diagnostic/analysis')
        assert rejected.status_code==422,rejected.text


def test_multiclass_unavailable_diagnostics_do_not_break_legacy_saved_result(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'multiclass-diagnostics.sqlite3')
    with TestClient(app) as client:
        dataset=storage.save('multiclass source',pd.DataFrame({'x':np.arange(90,dtype=float),'target':['A','B','C']*30}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['x'],'target':'target'}))
        assert all(component['status']=='unavailable' for component in job['result']['analysis']['diagnostics'].values())
        widget={'id':'multiclass','kind':'analysis','datasetId':dataset,'runId':job['id'],
                'view':'plot','config':{'kind':'bar','title':'Legacy confusion'}}
        saved=client.put('/api/dashboards/multiclass',json={'name':'Default model result','widgets':[widget]})
        assert saved.status_code==200,saved.text
        rejected=client.put('/api/dashboards/multiclass-diagnostic',json={
            'name':'Unavailable binary view','widgets':[{**widget,'diagnosticKey':'roc'}]})
        assert rejected.status_code==422 and 'two' in rejected.text.lower(),rejected.text
