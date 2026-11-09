"""Actual orientation and existing-model artifacts through typed provider paths."""
import copy
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from sklearn.metrics import average_precision_score

from app import agent,sql_analysis,storage
from app.cluster import shared_boards as shared
from app.main import app
from ..support.agent import configured,request,tool
from ..support.analysis_jobs import complete


def assert_no_private_preconditioning(value):
    if isinstance(value,dict):
        assert not {'preconditioning','anchor','prescale'}.intersection(value)
        for item in value.values():assert_no_private_preconditioning(item)
    elif isinstance(value,list):
        for item in value:assert_no_private_preconditioning(item)


@pytest.mark.parametrize('engine',['duckdb','polars'])
@pytest.mark.parametrize('positive',['event',''])
def test_actual_positive_choice_preflight_run_and_same_fit(engine,positive,tmp_path,monkeypatch,configured):
    from app.features.analytics import supervised
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'positive.sqlite3')
    rng=np.random.default_rng(18);frame=pd.DataFrame({'x':rng.normal(size=160),'z':rng.normal(size=160)})
    frame['target']=np.where(frame.x>0,positive,'no_event')
    calls={'fit':0,'split':0};original_fit,original_split=supervised.fit,supervised.train_test_split
    def fit(*args,**kwargs):calls['fit']+=1;return original_fit(*args,**kwargs)
    def split(*args,**kwargs):calls['split']+=1;return original_split(*args,**kwargs)
    monkeypatch.setattr(supervised,'fit',fit);monkeypatch.setattr(supervised,'train_test_split',split)
    with TestClient(app) as client:
        dataset=storage.save('actual positive event',frame)['id']
        config={'method':'logistic_classification','features':['x','z'],'target':'target',
                'classification_positive_class':positive,'observation_unit':'independent'}
        captured={}
        def provider(messages,tools,deadline):
            receipts={message['tool_call_id']:json.loads(message['content']) for message in messages if message['role']=='tool'}
            if not receipts:return {'tool_calls':[tool('validate_analysis',{'dataset_id':dataset,'config':config},'validate'),
                tool('run_analysis',{'dataset_id':dataset,'config':config},'run')]}
            captured.update(receipts);return {'content':'Submitted the explicitly selected event.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        assert captured['validate']['valid'] and captured['validate']['positive_class']==positive
        assert captured['validate']['class_levels']==[{'label':label,'count':int((frame.target==label).sum())} for label in sorted(frame.target.unique())]
        job=complete(client,captured['run']['id']);source=job['result']['analysis']
        assert calls=={'fit':1,'split':1}
        assert source['classification']['positive_class']==positive and source['classification']['probability_column']==0
        assert all(component['receipt']['positive_class']==positive and component['receipt']['probability_column']==0
                   and component['receipt']['positive_class_source']=='explicit' for component in source['diagnostics'].values())
        # A legacy rerun uses the same split/model; reporting orientation alone
        # cannot change its confusion counts or recorded fitted simulation.
        baseline=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={**config,'classification_positive_class':None}))['result']['analysis']
        assert source['tables']==baseline['tables'] and source['simulation']==baseline['simulation']
        assert source['evaluation']['test_rows']==baseline['evaluation']['test_rows']
        assert baseline['classification']['positive_class']=='no_event' and baseline['classification']['positive_class_source']=='legacy_class_order'


def test_invalid_or_multiclass_positive_rejects_before_fit(tmp_path,monkeypatch):
    from app.features.analytics import supervised
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'invalid-positive.sqlite3')
    def forbidden(*args,**kwargs):pytest.fail('Invalid orientation must reject before fitting')
    monkeypatch.setattr(supervised,'fit',forbidden)
    with TestClient(app) as client:
        for labels,chosen in ((['event','no_event']*40,'stale'),(['A','B','C']*30,'A')):
            dataset=storage.save('invalid choice',pd.DataFrame({'x':np.arange(len(labels),dtype=float),'target':labels}))['id']
            config={'method':'logistic_classification','features':['x'],'target':'target','classification_positive_class':chosen}
            checked=client.post(f'/api/datasets/{dataset}/analysis/validate',json=config)
            assert checked.status_code==200 and not checked.json()['valid'] and checked.json()['class_levels']
            rejected=client.post(f'/api/datasets/{dataset}/analysis',json=config)
            assert rejected.status_code==422,rejected.text


@pytest.mark.parametrize('method',['kaplan_meier','cox_ph','association_rules','autoregression'])
def test_actual_existing_artifact_provider_public_and_snapshot(method,tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'approved-existing.sqlite3')
    rng=np.random.default_rng(8);n=240
    frame=pd.DataFrame({'x':rng.normal(size=n),'z':rng.normal(size=n),'duration':np.arange(1,n+1,dtype=float),
        'event':(np.arange(n)%3!=0).astype(int),'time':np.arange(n,dtype=float),
        'measure':10+np.sin(np.arange(n)/5)+np.arange(n)*.02,
        'item_a':(np.arange(n)%3!=0).astype(int),'item_b':(np.arange(n)%3!=0).astype(int)})
    config={'method':method,'features':['x','z'],'target':'duration','event_column':'event'}
    if method=='kaplan_meier':config['features']=[]
    if method=='association_rules':config={'method':method,'features':['item_a','item_b']}
    if method=='autoregression':config={'method':method,'features':['measure'],'order_column':'time','hyperparameters':{'lags':3,'horizon':100}}
    with TestClient(app) as client:
        dataset=storage.save('safe existing outputs',frame)['id'];captured={}
        def submit(messages,tools,deadline):
            receipts={message['tool_call_id']:json.loads(message['content']) for message in messages if message['role']=='tool'}
            if not receipts:return {'tool_calls':[tool('run_analysis',{'dataset_id':dataset,'config':config},'run')]}
            captured.update(receipts);return {'content':'Submitted the requested existing method.'}
        monkeypatch.setattr(agent,'provider',submit);agent.chat(request(dataset))
        job=complete(client,captured['run']['id']);source=job['result']['analysis'];original=copy.deepcopy(source)
        widget={'id':'result','kind':'analysis','datasetId':dataset,'runId':job['id'],'view':'table','tableIndex':0,
                'config':{'kind':'bar','title':'Approved stored artifact'}}
        saved=client.put('/api/dashboards/existing-artifact',json={'name':'Stored results','widgets':[widget]})
        assert saved.status_code==200,saved.text
        source['simulation']={'history':['private observations']}
        for table in source['tables']:
            table['columns'].append('subject_id')
            if table['rows']:table['rows'][0]['subject_id']='private observations'
        if source.get('plot'):
            source['plot']['raw_history']=['private observations']
            source['plot']['data'][0]['subject_id']='private observations'
        if method=='kaplan_meier':source['survival']['subjects']=['private observations']
        actual_get=agent.jobs.get;monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        def read(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'read')]}
            captured['summary']=values[-1];return {'content':'Read the approved aggregate/model-output artifact.'}
        monkeypatch.setattr(agent,'provider',read);agent.chat(request(dataset))
        summary=captured['summary'];assert summary.get('error') is None and summary['tables']
        assert 'private observations' not in json.dumps(summary) and 'simulation' not in summary and 'plot' not in summary
        assert_no_private_preconditioning(summary)
        assert len(json.dumps(summary,ensure_ascii=False))<64000
        if method=='autoregression':
            assert len(summary['tables'][0]['rows'])==100 and summary['forecast']['kind']=='recursive_future'
            assert summary['forecast']['historical_prediction_rows_included'] is False
        if method=='kaplan_meier':assert summary['survival']['events']+summary['survival']['censored']==summary['used_rows']
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *args,**kwargs:board);monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:job)
        response=client.get('/api/shared-dashboards/grant/widgets/result/analysis')
        assert response.status_code==200 and 'private observations' not in response.text,response.text
        assert 'simulation' not in response.json()['result'] and dataset not in response.text
        assert_no_private_preconditioning(response.json()['result'])
        if method in {'kaplan_meier','autoregression'}:
            widget['view']='plot'
            plotted=client.get('/api/shared-dashboards/grant/widgets/result/analysis')
            assert plotted.status_code==200 and 'private observations' not in plotted.text,plotted.text
            if method=='kaplan_meier':
                assert plotted.json()['result']['plot']['step']=='end'
                assert plotted.json()['result']['plot']['censor_marks']
        monkeypatch.setattr(agent.jobs,'get',actual_get)
        def no_refit(*args,**kwargs):pytest.fail('Saved output reads must not refit')
        monkeypatch.setattr(sql_analysis,'run',no_refit)
        assert client.get('/api/analysis-runs/'+job['id']).json()['result']==original


def test_actual_long_rule_labels_have_exact_bounded_omissions(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'long-rules.sqlite3')
    names=[f'item{i:02}-'+'descriptor'*49 for i in range(30)]
    with TestClient(app) as client:
        dataset=storage.save('long rule names',pd.DataFrame({name:[1]*40 for name in names}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'association_rules','features':names,'hyperparameters':{'max_itemset':2}}))
        captured={}
        def read(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'rules')]}
            captured['result']=values[-1];return {'content':'Read bounded top rules with omitted counts.'}
        monkeypatch.setattr(agent,'provider',read);agent.chat(request(dataset))
        result=captured['result']
        assert result.get('error') is None and len(json.dumps(result,ensure_ascii=False))<64000
        assert result['rules']['matching_rules']==870
        shown=len(result['tables'][0]['rows'])
        assert 0<shown<=40 and result['rules']['returned_rule_rows']==shown
        assert result['rules']['omitted_matching_rules']==870-shown
        assert result['table_summary']['tables'][0]['omitted_rows']==870-shown


def test_actual_positive_class_discovery_uses_filtered_complete_cohort(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'cohort-class.sqlite3')
    frame=pd.DataFrame({'x':np.arange(120,dtype=float),'target':['A']*40+['B']*40+['C']*40,
        'partition':['keep']*80+['exclude']*40})
    frame.loc[:4,'x']=np.nan
    filters=[{'column':'partition','operator':'in','values':['keep']}]
    config={'method':'logistic_classification','features':['x'],'target':'target','classification_positive_class':'A'}
    with TestClient(app) as client:
        dataset=storage.save('Filtered positive-class cohort',frame)['id'];captured={}
        original_get=storage.get
        def authorized(identifier,*args,**kwargs):
            if identifier=='denied-dataset':raise HTTPException(403,'Source access denied')
            return original_get(identifier,*args,**kwargs)
        monkeypatch.setattr(storage,'get',authorized)
        opened=[];original_source=agent.engine.source
        def source(identifier,*args,**kwargs):
            opened.append(identifier);return original_source(identifier,*args,**kwargs)
        monkeypatch.setattr(agent.engine,'source',source)
        def provider(messages,tools,deadline):
            values={message['tool_call_id']:json.loads(message['content']) for message in messages if message['role']=='tool'}
            if not values:return {'tool_calls':[
                tool('validate_analysis',{'dataset_id':dataset,'config':config,'filters':filters},'valid'),
                tool('validate_analysis',{'dataset_id':dataset,'config':{**config,'classification_positive_class':'C'},'filters':filters},'stale'),
                tool('validate_analysis',{'dataset_id':dataset,'config':config,'filters':[{'column':'forged','operator':'in','values':['keep']}]},'forged'),
                tool('validate_analysis',{'dataset_id':'denied-dataset','config':config,'filters':filters},'denied'),
                tool('validate_analysis',{'dataset_id':dataset,'config':{**config,'classification_positive_class':None},'filters':[]},'whole'),
                tool('run_analysis',{'dataset_id':dataset,'config':config,'filters':filters},'run')]}
            captured.update(values);return {'content':'Use only the filtered complete cohort.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        assert captured['valid']['valid'] and captured['valid']['class_levels']==[{'label':'A','count':35},{'label':'B','count':40}],captured['valid']
        assert not captured['stale']['valid'] and captured['stale']['class_levels']==captured['valid']['class_levels']
        assert captured['forged'].get('error') and 'class_levels' not in captured['forged']
        assert captured['denied'].get('error') and 'class_levels' not in captured['denied'] and 'denied-dataset' not in opened
        assert captured['whole']['valid'] and captured['whole']['class_levels']==[{'label':'A','count':35},{'label':'B','count':40},{'label':'C','count':40}]
        source=complete(client,captured['run']['id'])['result']['analysis']
        assert source['classification']['positive_class']=='A' and source['plot']['labels']==['A','B']
        assert source['used_rows']==75
