"""Exact stored class labels remain recoverable under the existing tool limit."""
import copy
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import agent,storage,sql_analysis
from app.cluster import shared_boards as shared
from app.main import app
from ..support.agent import configured,request,tool
from ..support.analysis_jobs import complete


def test_actual_long_class_label_provider_pages_and_selected_public(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'label-pages.sqlite3')
    labels=[f'class{i:02}-'+'description-'*340 for i in range(20)]
    with TestClient(app) as client:
        dataset=storage.save('Long ontology labels',pd.DataFrame({'x':np.random.default_rng(5).normal(size=200),'target':labels*10}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'logistic_classification','features':['x'],'target':'target'}))
        source=job['result']['analysis'];original=copy.deepcopy(source)
        pages=[];bad=[]
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'first')]}
            last=values[-1]
            if last.get('error'):
                bad.append(last);return {'content':'The out-of-range class page was rejected.'}
            pages.append(last)
            offset=last['class_label_summary']['next_offset']
            if offset is None:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id'],'class_offset':21},'bad')]}
            return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id'],'class_offset':offset,'class_limit':20},f'page{offset}')]}
        def forbidden(*args,**kwargs):pytest.fail('Class-label reads must not refit')
        monkeypatch.setattr(sql_analysis,'run',forbidden)
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        assert bad and len(pages)>=2
        restored=[row for page in pages for row in page['class_labels']]
        assert restored==[{'class_index':index,'label':label} for index,label in enumerate(labels)]
        assert len({row['class_index'] for row in restored})==20
        for page in pages:
            assert not page.get('error') and len(json.dumps(page,ensure_ascii=False))<64000
            receipt=page['class_label_summary'];matrix=page['confusion_matrix']
            assert receipt['class_count']==20 and receipt['labels_truncated'] is False
            assert receipt['returned_classes']+receipt['omitted_classes']==20
            assert receipt['omitted_before']+receipt['returned_classes']+receipt['omitted_after']==20
            assert matrix['class_count']==20 and 'classes' not in matrix
            assert len(matrix['counts'])==20 and all(len(row)==20 for row in matrix['counts'])
            assert sum(map(sum,matrix['counts']))==source['evaluation']['test_rows']
            assert page['evaluation']==pages[0]['evaluation']
            assert 'simulation' not in page and 'plot' not in page
        widget={'id':'confusion','kind':'analysis','datasetId':dataset,'runId':job['id'],'view':'plot',
            'config':{'kind':'bar','title':'Chosen confusion matrix'}}
        assert client.put('/api/dashboards/class-label-pages',json={'name':'Stored exact labels','widgets':[widget]}).status_code==200
        source['simulation']={'history':['private predictions']};source['private']='private predictions'
        source['plot']['private']='private predictions'
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *a,**kw:board);monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:job)
        response=client.get('/api/shared-dashboards/grant/widgets/confusion/analysis')
        assert response.status_code==200 and response.json()['result']['plot']['labels']==labels,response.text[:200]
        assert 'private predictions' not in response.text and 'simulation' not in response.json()['result']
        assert client.get('/api/analysis-runs/'+job['id']).json()['result']==original


def test_class_pages_authorize_before_bounds_and_validate_typed_limits(monkeypatch):
    def denied(*args):raise HTTPException(403,'Not authorized')
    monkeypatch.setattr(agent.jobs,'get',denied)
    with pytest.raises(HTTPException) as error:
        agent.analysis_result(agent.AnalysisResultTool(job_id='private',class_offset=100000))
    assert error.value.status_code==403
    for fields in ({'class_offset':-1},{'class_limit':0},{'class_limit':21}):
        with pytest.raises(ValidationError):agent.AnalysisResultTool(job_id='private',**fields)
