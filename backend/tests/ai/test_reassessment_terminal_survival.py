"""Bounded Agent KM tables retain a reachable same-stored terminal estimate."""
import json
from contextlib import nullcontext

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app import agent, storage, sql_analysis
from app.cluster import shared_boards as shared
from app.main import app
from app.features.analytics.approved_evidence import survival_terminal
from ..support.agent import configured, request, tool
from ..support.analysis_jobs import complete


def test_actual_terminal_survival_provider_and_selected_public(tmp_path,monkeypatch,configured):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'terminal.sqlite3')
    n=3000
    with TestClient(app) as client:
        dataset=storage.save('Terminal follow-up',pd.DataFrame({'duration':np.arange(1,n+1,dtype=float),
            'event':(np.arange(n)%2==0).astype(int)}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'kaplan_meier','features':[],'target':'duration','event_column':'event'}))
        source=job['result']['analysis'];expected=source['tables'][0]['rows'][-1]
        # An independent product of event-time decrements, with final censoring.
        survival=float(np.prod(1-1/np.arange(n,1,-2,dtype=float)))
        captured={}
        def provider(messages,tools,deadline):
            values=[json.loads(message['content']) for message in messages if message['role']=='tool']
            if not values:return {'tool_calls':[tool('get_analysis_result',{'job_id':job['id']},'km')]}
            captured.update(values[-1]);return {'content':'Read the terminal stored aggregate.'}
        def no_refit(*args,**kwargs):raise AssertionError('Stored terminal reads must not refit')
        monkeypatch.setattr(sql_analysis,'run',no_refit)
        monkeypatch.setattr(agent,'provider',provider);agent.chat(request(dataset))
        terminal=captured['survival_terminal']
        assert terminal['status']=='available' and terminal['last_time']==3000
        assert np.isclose(terminal['last_survival'],survival) and terminal['last_survival']==expected['survival']
        assert terminal['at_risk']==1 and terminal['events']==0 and terminal['censored']==1
        assert terminal['risk_table_thinned'] and terminal['stored_risk_time_points']==1000
        assert len(captured['tables'][0]['rows'])==40 and captured['tables'][0]['rows'][-1]['time']==118
        assert captured['table_summary']['tables'][0]['omitted_rows']==960
        assert len(json.dumps(captured,ensure_ascii=False))<64000
        widget={'id':'km','kind':'analysis','datasetId':dataset,'runId':job['id'],'view':'plot',
            'config':{'kind':'line','title':'Stored KM'}}
        source['tables'][0]['rows'][-1]['subject_id']='private subjects'
        source['survival']['subjects']='private subjects'
        source['simulation']={'history':['private subjects']}
        board={'grant_id':'grant','owner_subject':'owner','workspace':'source','widgets':[widget]}
        monkeypatch.setattr(shared,'cluster_only',lambda:None)
        monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
        monkeypatch.setattr(shared,'access',lambda *a,**kw:board)
        monkeypatch.setattr(shared.repository,'get',lambda *a,**kw:job)
        for view in ('plot','summary','table'):
            widget['view']=view;widget['tableIndex']=0
            response=client.get('/api/shared-dashboards/grant/widgets/km/analysis')
            assert response.status_code==200,response.text
            assert response.json()['result']['survival_terminal']==terminal
            assert 'private subjects' not in response.text and 'simulation' not in response.json()['result']
            if view!='plot':assert not response.json()['result'].get('plot')


def test_historical_unverified_endpoint_stays_unavailable():
    source={'method':'kaplan_meier','tables':[{'title':'Kaplan–Meier (up to 1,000 time points)',
        'rows':[{'time':1.,'survival':.8,'at_risk':5,'events':1,'censored':0}]}]}
    assert survival_terminal(source)['status']=='unavailable'
