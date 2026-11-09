"""Saved all-pair family paging preserves global correction and child privacy."""
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import agent,storage
from app.cluster import shared_boards as shared
from app.main import app
from ..support.agent import configured,request,tool
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('large',[False,True])
def test_actual_contrast_provider_pages_family_and_selected_public_child(tmp_path,monkeypatch,configured,large):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'contrast-artifacts.sqlite3')
    if large:
        names=[f'feature{i:02}' for i in range(30)]
        labels=[f'group{i:02}-'+'description-'*10 for i in range(20)]
        frame=pd.DataFrame(np.random.default_rng(20).normal(size=(80,30)),columns=names)
        frame['group']=[label for label in labels for _ in range(4)]
    else:
        names=['x','z','constant'];frame=pd.DataFrame({'group':['A']*4+['B']*4+['C']*4,
            'x':[1.,2.,4.,5.,4.,8.,9.,12.,None,None,None,None],
            'z':[1.,2.,3.,4.,7.,9.,11.,14.,2.,5.,10.,12.],'constant':[7.]*12})
    with TestClient(app) as client:
        dataset=storage.save('complete requested family',frame)['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'welch_anova','features':names,'group':'group','welch_contrasts':'all_pairs','confidence_level':.9}))
        source=job['result']['analysis'];family=source['welch_contrasts']
        expected=5700 if large else 9
        assert family['requested_comparisons']==expected
        if not large:assert family['available_p_values']==4 and family['unavailable_comparisons']==5
        source_table=next(table for table in source['tables'] if table['title']=='Welch pairwise contrasts')
        assert len(source_table['rows'])==expected
        for item in [source,*[entry.get('result',{}) for entry in source['column_results']]]:
            if item.get('welch_contrasts'):item['welch_contrasts']['raw_rows']=['private observations']
            for table in item.get('tables',[]):
                if table['title']=='Welch pairwise contrasts':
                    table['columns'].append('source_row')
                    if table['rows']:table['rows'][0]['source_row']='private observations'
        actual_get=agent.jobs.get;monkeypatch.setattr(agent.jobs,'get',lambda *args:job)
        captured={}
        def provider(messages,tools,deadline):
            values={message['tool_call_id']:json.loads(message['content']) for message in messages if message['role']=='tool'}
            if 'overview' not in values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'overview')]}
            if 'page' not in values:
                captured['overview']=values['overview']
                next_offset=values['overview']['contrast_table_summary']['next_offset']
                captured['requested_offset']=next_offset or 0
                return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id'],'contrast_offset':next_offset or 0,'contrast_limit':2},'page'),
                    tool('get_analysis_result',{'job_id':job['id'],'column_index':1,'contrast_limit':2},'child')]}
            captured.update(values);return {'content':'Read requested contrasts with global Holm and pointwise intervals.'}
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        for key in ('overview','page','child'):
            result=captured[key]
            assert result.get('error') is None and len(json.dumps(result,ensure_ascii=False))<64000
            assert result['welch_contrasts']['requested_comparisons']==expected
            assert result['welch_contrasts']['coverage']=='pointwise' and result['welch_contrasts']['correction']=='Holm'
            assert result['welch_contrasts']['family_scope']=='all_requested_features'
            assert 'private observations' not in json.dumps(result)
            summary=result['contrast_table_summary']
            assert summary['omitted_rows']+summary['returned_rows']==summary['source_rows']
            rows=next(table['rows'] for table in result['tables'] if table['title']=='Welch pairwise contrasts')
            assert len(rows)==summary['returned_rows']
            assert all(row['confidence_level']==.9 and row['coverage']=='pointwise' for row in rows)
        assert captured['page']['contrast_table_summary']['offset']==captured['requested_offset']
        assert captured['child']['welch_contrasts']['column_requested_comparisons']==(190 if large else 3)
        with pytest.raises(HTTPException):agent.analysis_result(agent.AnalysisResultTool(job_id=job['id'],contrast_offset=expected+1))
        child=source['column_results'][1]['result'];index=next(i for i,table in enumerate(child['tables']) if table['title']=='Welch pairwise contrasts')
        widget={'id':'contrasts','kind':'analysis','datasetId':dataset,'runId':job['id'],'columnIndex':1,
            'view':'table','tableIndex':index,'config':{'kind':'bar','title':'Selected contrast feature'}}
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None);monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *args,**kwargs:board);monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:job)
        public=client.get('/api/shared-dashboards/grant/widgets/contrasts/analysis')
        assert public.status_code==200,public.text
        result=public.json()['result'];assert result['welch_contrasts']['requested_comparisons']==expected
        assert {row['feature'] for row in result['tables'][0]['rows']}=={names[1]}
        assert 'private observations' not in public.text and dataset not in public.text
        if large:assert names[0] not in public.text and names[2] not in public.text
        monkeypatch.setattr(agent.jobs,'get',actual_get)
