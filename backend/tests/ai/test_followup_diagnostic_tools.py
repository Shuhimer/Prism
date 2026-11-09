"""Actual provider/model evidence and same-heldout diagnostic selection."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import agent, storage, sql_analysis
from app.analysis import AnalysisConfig
from app.main import app
from app.features.analytics import supervised, classifier_diagnostics
from ..support.agent import configured, request, tool
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('method',['logistic_classification','random_forest_classification','gradient_boosting_classification'])
def test_classifier_diagnostics_use_exact_existing_holdout_and_one_fit(tmp_path,monkeypatch,method):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'same-evaluation.sqlite3')
    rng=np.random.default_rng(14)
    frame=pd.DataFrame({'x':rng.normal(size=160),'z':rng.normal(size=160)})
    frame['target']=np.where(frame.x+frame.z*.3>0,'positive','negative')
    split,counts={}, {'fit':0,'split':0,'diagnostics':0}
    original_split,original_fit,original_build=supervised.train_test_split,supervised.fit,classifier_diagnostics.build
    def split_once(*args,**kwargs):
        counts['split']+=1
        values=original_split(*args,**kwargs);split['actual']=values[3].to_numpy().copy();return values
    def fit_once(*args,**kwargs):counts['fit']+=1;return original_fit(*args,**kwargs)
    def build_once(actual,proba,classes,evaluation,*args,**kwargs):
        counts['diagnostics']+=1
        assert np.array_equal(actual,split['actual'])
        before=proba.copy();result=original_build(actual,proba,classes,evaluation,*args,**kwargs)
        assert np.array_equal(before,proba)
        return result
    monkeypatch.setattr(supervised,'train_test_split',split_once)
    monkeypatch.setattr(supervised,'fit',fit_once)
    monkeypatch.setattr(classifier_diagnostics,'build',build_once)
    with TestClient(app):
        dataset=storage.save('same evaluation classifier',frame)['id']
        result=sql_analysis.run(dataset,AnalysisConfig(method=method,features=['x','z'],target='target',
            observation_unit='independent',hyperparameters={'n_estimators':10,'max_iter':30}))
    assert counts=={'fit':1,'split':1,'diagnostics':1}
    assert result['plot']['kind']=='heatmap'
    assert set(result['diagnostics'])=={'reliability','precision_recall','roc'}
    assert all(component['receipt']['evaluation_rows']==result['evaluation']['test_rows'] for component in result['diagnostics'].values())
    from app.features.analytics.evaluation import public_evaluation
    assert all(component['evaluation']==public_evaluation(result['evaluation']) for component in result['diagnostics'].values())


def test_actual_provider_existing_evidence_and_selected_aggregate_privacy(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'diagnostic-provider.sqlite3')
    rng=np.random.default_rng(44)
    frame=pd.DataFrame({'x':rng.normal(size=200),'z':rng.normal(size=200)})
    frame['target']=np.where(frame.x>0,'Y','N')
    with TestClient(app) as client:
        dataset=storage.save('diagnostic assistant source',frame)['id']
        captured={}
        config={'method':'logistic_classification','features':['x','z'],'target':'target','observation_unit':'independent'}
        def submit(messages,tools,deadline):
            receipts={m['tool_call_id']:json.loads(m['content']) for m in messages if m['role']=='tool'}
            if not receipts:return {'tool_calls':[tool('run_analysis',{'dataset_id':dataset,'config':config},'run')]}
            captured.update(receipts);return {'content':'Submitted the original evaluation once.'}
        monkeypatch.setattr(agent,'provider',submit);agent.chat(request(dataset))
        job=complete(client,captured['run']['id']);source=job['result']['analysis']
        source['evaluation']['raw_rows']=['private predictions']
        source['tables'][0]['columns'].append('raw_prediction')
        source['tables'][0]['rows'][0]['raw_prediction']='private predictions'
        for component in source['diagnostics'].values():
            component['receipt']['probabilities']=['private predictions']
            component['plot']['data'][0]['row_id']='private predictions'
            component['tables'][0]['columns'].append('raw_prediction')
            component['tables'][0]['rows'][0]['raw_prediction']='private predictions'
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        def read(messages,tools,deadline):
            receipts={m['tool_call_id']:json.loads(m['content']) for m in messages if m['role']=='tool'}
            if not receipts:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'default'),
                tool('get_analysis_result',{'job_id':job['id'],'diagnostic_key':'reliability'},'reliability'),
                tool('get_analysis_result',{'job_id':job['id'],'diagnostic_key':'roc'},'roc')]}
            captured.update(receipts);return {'content':'Read stored aggregate evidence without refitting.'}
        monkeypatch.setattr(agent,'provider',read);agent.chat(request(dataset))
        default=captured['default']
        assert default['evaluation']['test_rows']==source['evaluation']['test_rows']
        assert default['tables'][0]['title']=='Confusion matrix (actual rows, predicted columns)'
        assert {item['key'] for item in default['available_diagnostics']}=={'reliability','precision_recall','roc'}
        for key in ('default','reliability','roc'):
            result=captured[key];assert result.get('error') is None
            assert 'private predictions' not in json.dumps(result) and len(json.dumps(result,ensure_ascii=False))<64000
            assert 'plot' not in result
        assert captured['reliability']['diagnostic_receipt']['positive_class']=='Y'
        assert captured['reliability']['diagnostic_key']=='reliability'
        assert 'diagnostics' not in captured['reliability']
        with pytest.raises(HTTPException):agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'],diagnostic_key='residual_qq'))
        def denied(*args):raise HTTPException(403,'Denied job')
        monkeypatch.setattr(agent.jobs,'get',denied)
        with pytest.raises(HTTPException) as denied_job:
            agent.analysis_result(agent.AnalysisResultTool(job_id='private',diagnostic_key='roc'))
        assert denied_job.value.status_code==403


@pytest.mark.parametrize('method',['pca','ridge','random_forest_regression','kmeans'])
def test_existing_aggregate_allowlist_excludes_assignments(tmp_path,monkeypatch,method):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'safe-existing.sqlite3')
    rng=np.random.default_rng(2);frame=pd.DataFrame(rng.normal(size=(80,3)),columns=['x','z','target'])
    with TestClient(app) as client:
        dataset=storage.save('existing aggregate source',frame)['id']
        config={'method':method,'features':['x','z'],'target':'target' if method not in {'pca','kmeans'} else '',
                'hyperparameters':{'n_estimators':10}}
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))
        source=job['result']['analysis']
        for table in source['tables']:
            table['columns'].append('source_row');
            if table['rows']:table['rows'][0]['source_row']='private assignment'
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        summary=agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
        assert 'private assignment' not in json.dumps(summary)
        if method=='kmeans':assert summary['tables']==[]
        else:assert summary['tables'] and summary['table_summary']['tables'][0]['row_limit']==40


def test_actual_thirty_mean_intervals_provider_wire_preserves_all_effects(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'mean-family-wire.sqlite3')
    rng=np.random.default_rng(40)
    frame=pd.DataFrame(rng.normal(size=(80,30)),columns=[f'measure{i}' for i in range(30)])
    with TestClient(app) as client:
        dataset=storage.save('thirty independent intervals',frame)['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'onesample_t','features':list(frame.columns),'confidence_level':.99}))
        captured={}
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'overview')]}
            captured['overview']=values[-1];return {'content':'Read all thirty pointwise mean intervals.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        result=captured['overview']
        assert result.get('error') is None and len(json.dumps(result,ensure_ascii=False))<64000
        assert len(result['column_results'])==30
        for child in result['column_results']:
            receipt=child['mean_inference']
            assert receipt['confidence_level']==.99 and receipt['coverage']=='pointwise'
            assert {'estimate','ci_lower','ci_upper','ci_lower_text','ci_upper_status'}<=set(receipt)


def test_actual_twenty_long_class_labels_confusion_fits_provider_wire(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'long-class-wire.sqlite3')
    labels=[f'class{i:02}-'+'descriptive-label-'*12 for i in range(20)]
    with TestClient(app) as client:
        dataset=storage.save('long class descriptions',pd.DataFrame({'x':np.random.default_rng(5).normal(size=200),
            'target':labels*10}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['x'],'target':'target'}))
        captured={}
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'matrix')]}
            captured['matrix']=values[-1];return {'content':'Read all class confusion counts.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        result=captured['matrix']
        assert result.get('error') is None and len(json.dumps(result,ensure_ascii=False))<64000
        matrix=result.get('confusion_matrix')
        if matrix is not None:
            assert matrix['classes']==labels and sum(map(sum,matrix['counts']))==job['result']['analysis']['evaluation']['test_rows']
        else:
            table=result['tables'][0]
            assert len(table['rows'])==20 and set(table['columns'][1:])==set(labels)


def test_class_named_actual_does_not_overwrite_confusion_row_identity(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'class-name-collision.sqlite3')
    with TestClient(app) as client:
        dataset=storage.save('class label collision',pd.DataFrame({'x':np.linspace(-2,2,80),
            'target':['actual']*40+['other']*40}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['x'],'target':'target'}))
        source=job['result']['analysis']
        table=source['tables'][0]
        assert len(table['columns'])==len(set(table['columns']))
        assert {row[table['columns'][0]] for row in table['rows']}=={'actual','other'}
        monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        summary=agent.analysis_result(agent.AnalysisResultTool(job_id=job['id']))
        assert summary['confusion_matrix']['missing_cells']==0
        assert sum(map(sum,summary['confusion_matrix']['counts']))==source['evaluation']['test_rows']
