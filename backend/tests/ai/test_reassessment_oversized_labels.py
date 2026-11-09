"""An unsupported exact-label size must not hide valid aggregate evidence."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import agent,storage,sql_analysis
from app.main import app
from ..support.agent import configured,request,tool
from ..support.analysis_jobs import complete
from app.features.analytics import supervised


@pytest.mark.parametrize('multibyte',[False,True])
def test_actual_oversized_class_entry_advances_and_preserves_all_counts(tmp_path,monkeypatch,configured,multibyte):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'oversized.sqlite3')
    giant='class00-'+('다'*72000 if multibyte else 'description-'*6000)
    labels=[giant]+[f'class{i:02}-ordinary' for i in range(1,20)]
    with TestClient(app) as client:
        dataset=storage.save('Oversized exact class name',pd.DataFrame({'x':np.random.default_rng(5).normal(size=200),'target':labels*10}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['x'],'target':'target'}))
        source=job['result']['analysis'];pages=[]
        def no_fit(*args,**kwargs):pytest.fail('Oversized-label reads must not refit')
        monkeypatch.setattr(sql_analysis,'run',no_fit)
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id'],'class_limit':1},'first')]}
            page=values[-1];assert not page.get('error'),page;pages.append(page)
            offset=page['class_label_summary']['next_offset']
            if offset is None:return {'content':'Counts remain available; one exact label exceeds the Agent budget.'}
            assert offset>page['class_label_summary']['offset'] and len(pages)<3
            return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id'],'class_offset':offset},f'next{offset}')]}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        assert len(pages)==2
        row=pages[0]['class_labels'][0]
        assert row['class_index']==0 and row['status']=='unavailable_label_budget'
        assert row['character_count']==len(giant) and 'label' not in row and row['recovery']
        first=pages[0]['class_label_summary']
        assert first['returned_classes']==1 and first['returned_exact_labels']==0 and first['unavailable_labels']==1
        assert first['next_offset']==1 and first['labels_truncated'] is False
        assert pages[1]['class_labels']==[{'class_index':index,'label':label} for index,label in enumerate(labels) if index]
        for page in pages:
            assert len(json.dumps(page,ensure_ascii=False))<64000 and giant not in json.dumps(page,ensure_ascii=False)
            assert page['confusion_matrix']['class_count']==20
            assert sum(map(sum,page['confusion_matrix']['counts']))==source['evaluation']['test_rows']
            assert page['evaluation']==pages[0]['evaluation'] and page['metrics']==pages[0]['metrics']
            assert 'simulation' not in page and 'plot' not in page
        assert client.get('/api/analysis-runs/'+job['id']).json()['result']['plot']['labels']==labels


@pytest.mark.parametrize('giant_positive',[False,True])
def test_actual_binary_diagnostics_keep_orientation_when_label_unavailable(tmp_path,monkeypatch,configured,giant_positive):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'binary-oversized.sqlite3')
    giant=('z' if giant_positive else 'a')+'다'*72000
    ordinary='a-small' if giant_positive else 'z-small'
    labels=[giant,ordinary]
    with TestClient(app) as client:
        dataset=storage.save('Large binary orientation label',pd.DataFrame({'x':np.random.default_rng(9).normal(size=200),'target':labels*100}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['x'],'target':'target'}))
        source=job['result']['analysis'];captured={}
        def provider(messages,tools,deadline):
            values={message['tool_call_id']:json.loads(message['content']) for message in messages if message['role']=='tool'}
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id'],'diagnostic_key':key},key)
                for key in ('roc','reliability','precision_recall')]}
            captured.update(values);return {'content':'Report the same diagnostic metrics with indexed label identity.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        role='positive_class' if giant_positive else 'negative_class';index=1 if giant_positive else 0
        other='negative_class' if giant_positive else 'positive_class'
        for key,result in captured.items():
            assert not result.get('error') and len(json.dumps(result,ensure_ascii=False))<64000
            assert giant not in json.dumps(result,ensure_ascii=False)
            receipt=result['diagnostic_receipt'];original=source['diagnostics'][key]
            assert role not in receipt and receipt[f'{role}_index']==index
            assert receipt[f'{role}_label_status']=='unavailable_label_budget' and receipt[f'{role}_character_count']==len(giant)
            assert receipt[other]==ordinary and receipt['probability_column']==original['receipt']['probability_column']
            assert receipt['positive_rows']==original['receipt']['positive_rows'] and receipt['negative_rows']==original['receipt']['negative_rows']
            assert result['metrics']==original['metrics'] and result['evaluation']==original['evaluation']
            assert result['unavailable_class_labels'][0]['class_index']==index


@pytest.mark.parametrize('giant_positive',[False,True])
def test_actual_filtered_preflight_retains_counts_and_event_identity_before_one_fit(tmp_path,monkeypatch,configured,giant_positive):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'large-preflight.sqlite3')
    giant=('z' if giant_positive else 'a')+'다'*72000
    ordinary='a-small' if giant_positive else 'z-small'
    frame=pd.DataFrame({'x':np.random.default_rng(11).normal(size=180),'target':[giant]*60+[ordinary]*60+['excluded']*60,
        'partition':['keep']*120+['exclude']*60})
    frame.loc[:4,'x']=np.nan
    config={'method':'logistic_classification','features':['x'],'target':'target'}
    filters=[{'column':'partition','operator':'in','values':['keep']}]
    calls={'fit':0,'split':0};actual_fit,actual_split=supervised.fit,supervised.train_test_split
    def fit(*args,**kwargs):calls['fit']+=1;return actual_fit(*args,**kwargs)
    def split(*args,**kwargs):calls['split']+=1;return actual_split(*args,**kwargs)
    monkeypatch.setattr(supervised,'fit',fit);monkeypatch.setattr(supervised,'train_test_split',split)
    with TestClient(app) as client:
        dataset=storage.save('Oversized filtered class discovery',frame)['id'];captured={}
        # The UI/API keeps the exact label. Only the Agent wire projection changes.
        raw=client.post(f'/api/datasets/{dataset}/analysis/validate',json=config).json()
        assert giant in [row['label'] for row in raw['class_levels']] and calls=={'fit':0,'split':0}
        def provider(messages,tools,deadline):
            values={message['tool_call_id']:json.loads(message['content']) for message in messages if message['role']=='tool'}
            if not values:return {'tool_calls':[
                tool('validate_analysis',{'dataset_id':dataset,'config':config,'filters':filters},'validate'),
                tool('run_analysis',{'dataset_id':dataset,'config':config,'filters':filters},'run')]}
            captured.update(values);return {'content':'Use the same filtered cohort and unchanged event orientation.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        checked=captured['validate'];assert not checked.get('error') and checked['valid']
        assert checked['class_count']==2 and len(json.dumps(checked,ensure_ascii=False))<64000
        index=1 if giant_positive else 0;role='positive_class' if giant_positive else 'negative_class'
        row=checked['class_levels'][index]
        assert row['status']=='unavailable_label_budget' and row['character_count']==len(giant) and row['count']==55
        assert 'label' not in row and row['class_index']==index
        assert checked['class_levels'][1-index]['label']==ordinary and checked['class_levels'][1-index]['count']==60
        assert checked[f'{role}_index']==index and checked[f'{role}_label_status']=='unavailable_label_budget'
        source=complete(client,captured['run']['id'])['result']['analysis']
        assert calls=={'fit':1,'split':1} and source['used_rows']==115
        assert source['classification'][role]==giant and source['classification']['probability_column']==checked['probability_column']
