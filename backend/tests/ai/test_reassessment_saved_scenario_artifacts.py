"""Saved hypothetical outputs cross Agent/public paths without another fit."""
import copy
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import agent,storage,sql_analysis
from app.cluster import shared_boards as shared
from app.main import app
from app.features.analytics import supervised
from ..support.agent import configured,request,tool
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('classification',[False,True])
@pytest.mark.parametrize('surface',[False,True])
def test_actual_saved_scenario_agent_and_public_selected_artifact(tmp_path,monkeypatch,configured,classification,surface):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'scenario-artifacts.sqlite3')
    rng=np.random.default_rng(9);x=rng.normal(size=160);z=rng.normal(size=160)
    frame=pd.DataFrame({'x':x,'z':z,'target':np.where(x+z>0,'yes','no') if classification else 2*x-.3*z})
    method='logistic_classification' if classification else 'ridge'
    config={'method':method,'features':['x','z'],'target':'target'}
    with TestClient(app) as client:
        dataset=storage.save('Stored hypothetical outputs',frame)['id']
        fitted=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))
        def no_fit(*args,**kwargs):pytest.fail('Saved scenario creation/read must reuse the fitted predictor')
        monkeypatch.setattr(supervised,'fit',no_fit);monkeypatch.setattr(supervised,'train_test_split',no_fit)
        spec={'values':{'x':2.,'z':-.2},'vary':'x','lower':-1.,'upper':1.,'points':3}
        if surface:spec['surface']={'x':'x','y':'z','x_lower':-1.,'x_upper':1.,'y_lower':-1.,'y_upper':1.,'points':3,
            'class_label':'yes' if classification else None}
        scenario=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={**config,
            'scenario_run_id':fitted['id'],'scenario':spec}))
        source=scenario['result']['analysis'];original=copy.deepcopy(source)
        monkeypatch.setattr(sql_analysis,'run',no_fit)
        captured={}
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':scenario['id']},'scenario')]}
            captured.update(values[-1]);return {'content':'Read only the two saved hypothetical outcomes.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        assert not captured.get('error') and len(json.dumps(captured,ensure_ascii=False))<64000
        receipt=captured['scenario_output'];assert receipt['output_cases']==2 and receipt['source_run_id']==fitted['id']
        assert receipt['kind']=='stored_hypothetical' and 'not observed outcomes' in receipt['interpretation']
        for case in ('baseline','scenario'):
            expected=source['scenario_result'][case];actual=receipt[case]
            if classification:
                labels=source['simulation']['classes']
                assert actual['predicted_class_index']==labels.index(expected['prediction'])
                assert actual['probabilities']==[{'class_index':i,'probability':expected['probabilities'][label]} for i,label in enumerate(labels)]
                assert captured['class_labels']==[{'class_index':i,'label':label} for i,label in enumerate(labels)]
            else:assert actual['prediction']==expected['prediction']
        recorded=fitted['result']['analysis']['evaluation']
        assert captured['evaluation']=={key:value for key,value in recorded.items() if key not in {
            'dataset_pins','definition_sha256','physical_version_id'}}
        assert captured['evaluation']['evaluation_id']==recorded['evaluation_id']
        assert captured['tables']==[] and captured['metrics']==[]
        assert 'simulation' not in captured and 'plot' not in captured and 'parameters' not in captured
        widget={'id':'scenario','kind':'analysis','datasetId':dataset,'runId':scenario['id'],'view':'plot',
            'config':{'kind':'scatter','title':'Recorded sensitivity'}}
        assert client.put('/api/dashboards/scenario-artifacts',json={'name':'Same fitted model','widgets':[widget]}).status_code==200
        source['simulation']['private']='secret model state';source['scenario_result']['private']='secret model state'
        source['plot']['private']='secret model state'
        if surface:
            source['plot']['surface']['private']='secret model state';source['plot']['surface']['cells'][0]['private']='secret model state'
        else:source['plot']['data'][0]['private']='secret model state'
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *a,**kw:board);monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:scenario)
        response=client.get('/api/shared-dashboards/grant/widgets/scenario/analysis')
        assert response.status_code==200,response.text
        result=response.json()['result'];assert 'secret model state' not in response.text
        assert 'simulation' not in result and 'scenario_result' not in result and fitted['id'] not in response.text
        if surface:
            assert result['plot']['surface']['cells'][0]==original['plot']['surface']['cells'][0]
            assert result['plot']['surface']['joint_support_counts']==original['plot']['surface']['joint_support_counts']
            assert len(result['plot']['surface']['cells'])==9
        else:assert result['plot']['data']==original['plot']['data']
        malformed=copy.deepcopy(scenario)
        malformed['result']['analysis']['scenario_result']['baseline']['prediction']={'private':'invalid'}
        monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:malformed)
        assert client.get('/api/shared-dashboards/grant/widgets/scenario/analysis').status_code==422
        oversized=copy.deepcopy(scenario)
        if surface:oversized['result']['analysis']['plot']['surface']['cells']*=50
        else:oversized['result']['analysis']['plot']['data']*=400
        monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:oversized)
        assert client.get('/api/shared-dashboards/grant/widgets/scenario/analysis').status_code==422
        if classification:
            forged=copy.deepcopy(fitted);forged['result']['analysis']['plot']=original['plot']
            monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:forged)
            assert client.get('/api/shared-dashboards/grant/widgets/scenario/analysis').status_code==422
        assert client.get('/api/analysis-runs/'+scenario['id']).json()['result']==original


def test_scenario_summary_authorizes_before_any_state_lookup(monkeypatch):
    def denied(*args):raise HTTPException(403,'Not authorized')
    monkeypatch.setattr(agent.jobs,'get',denied)
    with pytest.raises(HTTPException) as error:agent.analysis_result(agent.AnalysisResultTool(job_id='private',class_offset=100000))
    assert error.value.status_code==403


def test_actual_hypothetical_class_probabilities_reuse_oversized_label_contract(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'large-scenario.sqlite3')
    giant='z-'+'다'*72000
    frame=pd.DataFrame({'x':np.linspace(-2,2,128),'target':['a-small']*64+[giant]*64})
    with TestClient(app) as client:
        dataset=storage.save('Hypothetical class dictionary',frame)['id']
        config={'method':'logistic_classification','features':['x'],'target':'target'}
        fitted=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))
        scenario=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={**config,
            'scenario_run_id':fitted['id'],'scenario':{'values':{'x':2.}}}))
        captured={}
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':scenario['id'],'class_offset':1,'class_limit':1},'large')]}
            captured.update(values[-1]);return {'content':'Use the indexed class identity without inventing shortened text.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        assert not captured.get('error') and len(json.dumps(captured,ensure_ascii=False))<64000
        assert giant not in json.dumps(captured,ensure_ascii=False)
        assert captured['class_labels'][0]['status']=='unavailable_label_budget' and captured['class_labels'][0]['class_index']==1
        output=captured['scenario_output']['scenario']
        assert output['predicted_class_index']==1
        actual=scenario['result']['analysis']['scenario_result']['scenario']['probabilities']
        assert output['probabilities']==[{'class_index':0,'probability':actual['a-small']},{'class_index':1,'probability':actual[giant]}]


def test_actual_stored_autoregression_scenario_public_plot_retains_finite_y(tmp_path,monkeypatch):
    from app.features.analytics import forecast
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'ar-scenario.sqlite3')
    time=np.arange(120,dtype=float)
    with TestClient(app) as client:
        dataset=storage.save('Recorded lag sensitivity',pd.DataFrame({'time':time,'measure':10+.02*time+np.sin(time/5)}))['id']
        config={'method':'autoregression','features':['measure'],'order_column':'time','hyperparameters':{'lags':3,'horizon':3}}
        fitted=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))
        state=fitted['result']['analysis']['simulation'];values=dict(zip(state['features'],state['baseline']));vary=state['features'][0]
        def no_fit(*args,**kwargs):pytest.fail('A stored lag scenario must not refit the forecast')
        monkeypatch.setattr(forecast,'fit',no_fit)
        scenario=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={**config,
            'scenario_run_id':fitted['id'],'scenario':{'values':values,'vary':vary,
                'lower':values[vary]-.5,'upper':values[vary]+.5,'points':3}}))
        widget={'id':'lag','kind':'analysis','datasetId':dataset,'runId':scenario['id'],'view':'plot',
            'config':{'kind':'scatter','title':'Recorded lag sensitivity'}}
        assert client.put('/api/dashboards/lag-scenario',json={'name':'Stored forecast sensitivity','widgets':[widget]}).status_code==200
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *a,**kw:board);monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:scenario)
        response=client.get('/api/shared-dashboards/grant/widgets/lag/analysis')
        assert response.status_code==200,response.text
        plot=response.json()['result']['plot']
        assert plot['kind']=='scatter' and plot['data']==scenario['result']['analysis']['plot']['data']
        assert len(plot['data'])==3 and all(np.isfinite(row['y']) for row in plot['data'])
