"""Numerical references, safe prediction parity, and API-to-board contracts."""
import io
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.cross_decomposition import PLSRegression
from app.analysis import AnalysisConfig, run
from ..support.analysis import apply_expansion_settings
from app.features.analytics.simulation import encode, predict, simulate, ScenarioRequest


@pytest.fixture
def data():
    rng=np.random.default_rng(72);x=rng.normal(size=180);z=rng.normal(size=180)
    row=np.arange(180);mixed_group4=np.tile(np.array(['g1','g2','g3','g4']),45)
    group_offset=pd.Series(mixed_group4).map({'g1':-3.,'g2':-1.,'g3':1.,'g4':3.}).to_numpy()
    return pd.DataFrame({'x':x,'z':z,'y':2*x-z+.1*rng.normal(size=180),'w':rng.normal(size=180),
        'class':np.where(x>0,'yes','no'),'order':row,'timestamp':pd.date_range('2020-01-01',periods=180,freq='D'),
        'duration':np.arange(1,181),'event':row%3!=0,'a':(x>0).astype(int),'b':(x>0).astype(int),
        'group':np.where(row%2,'A','B'),'rhs':np.full(180,10.),'relation':np.full(180,'<='),
        'mixed_group4':mixed_group4,'mixed_y':group_offset+2*x+rng.normal(0,.5,180),
        'pos_x':np.abs(x)+.1,'pos_z':np.abs(z)+.1})


@pytest.mark.parametrize('estimator,classification',[(LogisticRegression(),True),(RandomForestClassifier(n_estimators=10,max_depth=3,random_state=1),True),(HistGradientBoostingClassifier(max_iter=20),True),(HistGradientBoostingRegressor(max_iter=20),False),(Ridge(),False),(SVR(),False),(PLSRegression(n_components=2,scale=False),False)])
def test_portable_prediction_matches_sklearn(data,estimator,classification):
    x=data[['x','z']];y=data['class'] if classification else data.y
    model=make_pipeline(StandardScaler(),estimator).fit(x,y)
    state=encode(model,x,['x','z'],'target',classification)
    for index in [3,77,150]:
        values=x.iloc[index].tolist();actual=predict(state,values)
        if classification:
            assert actual['prediction']==model.predict(x.iloc[[index]])[0]
            assert list(actual['probabilities'].values())==pytest.approx(model.predict_proba(x.iloc[[index]])[0])
        else:assert actual['prediction']==pytest.approx(np.asarray(model.predict(x.iloc[[index]])).ravel()[0],rel=1e-7,abs=1e-8)


@pytest.mark.parametrize('method',['logistic_classification','random_forest_classification','gradient_boosting_classification'])
def test_classifier_and_search(data,method):
    result=run(data,AnalysisConfig(method=method,features=['x','z'],target='class',hyperparameters={'n_estimators':10,'max_iter':20},tuning={'enabled':True,'folds':2,'trials':2}))
    assert result['used_rows']==180
    assert result['search']['trials']==2
    assert result['plot']['kind']=='heatmap'
    assert np.isclose(sum(predict(result['simulation'],[0,0])['probabilities'].values()),1)


def test_apriori_known_identical_items(data):
    result=run(data,AnalysisConfig(method='association_rules',features=['a','b']))
    rows=result['tables'][0]['rows'];support=data.a.mean()
    assert len(rows)==2
    for row in rows:
        assert row['support']==pytest.approx(support)
        assert row['confidence']==1
        assert row['lift']==pytest.approx(1/support)


def test_km_right_censoring_ties():
    frame=pd.DataFrame({'duration':[1,2,2,3,4],'event':[1,1,0,1,0]})
    result=run(frame,AnalysisConfig(method='kaplan_meier',features=['duration'],target='duration',event_column='event'))
    assert [r['survival'] for r in result['tables'][0]['rows']]==pytest.approx([.8,.6,.3,.3])
    assert [r['censored'] for r in result['tables'][0]['rows']]==[0,1,0,1]
    assert result['plot']['step']=='end' and result['plot']['data'][0]['value']==1


def test_cox_direction_and_scenario():
    rng=np.random.default_rng(3);x=rng.normal(size=400);duration=rng.exponential(np.exp(-x));frame=pd.DataFrame({'x':x,'duration':duration,'event':np.ones(400)})
    result=run(frame,AnalysisConfig(method='cox_ph',features=['x'],target='duration',event_column='event',alpha=.1,hyperparameters={'survival_time':1}))
    assert result['tables'][0]['rows'][0]['coefficient']>0
    state=result['simulation'];assert predict(state,[1])['prediction']<predict(state,[-1])['prediction']


def test_forecast_order_and_no_random_sample(data):
    frame=pd.DataFrame({'t':np.arange(120),'y':np.arange(120,dtype=float)})
    request=AnalysisConfig(method='autoregression',features=['y'],order_column='t',alpha=.01,hyperparameters={'lags':3,'horizon':4},tuning={'enabled':True,'folds':2,'trials':2})
    a=run(frame,request);b=run(frame.sample(frac=1,random_state=2),request)
    assert a['tables'][-1]['rows']==b['tables'][-1]['rows']
    assert a['tables'][-1]['rows'][0]['prediction']==pytest.approx(120,abs=.1)
    frame.loc[1,'t']=0
    with pytest.raises(HTTPException):run(frame,request)


def test_scenario_inputs_and_extrapolation(data):
    result=run(data,AnalysisConfig(method='ridge',features=['x','z'],target='y'))
    state=result['simulation'];out=simulate(state,ScenarioRequest(values={'x':50,'z':0},vary='x',lower=-2,upper=2,points=5))
    assert out['outside_training_range']==['x'] and len(out['curve'])==5
    with pytest.raises(HTTPException):simulate(state,ScenarioRequest(values={'unknown':1}))


from typing import get_args

@pytest.mark.parametrize('method',get_args(AnalysisConfig.model_fields['method'].annotation))
def test_all_methods_api_projection_and_board(tmp_path,monkeypatch,data,method):
    from fastapi.testclient import TestClient
    from app import storage
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'extended.sqlite3')
    from app.main import app
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('extended.csv',data.to_csv(index=False).encode(),'text/csv')})
        assert uploaded.status_code==200,uploaded.text
        dataset=uploaded.json()['id']
        features=['x','z'];target='y';event='';order=''
        if method.endswith('_classification'):target='class'
        if method=='ruptures':order='order'
        if method in {'cusum','pettitt'}:features=['x'];order='order'
        if method=='friedman':features=['x','z','w']
        if method=='autoregression':features=['y'];target='';order='order'
        if method=='association_rules':features=['a','b'];target=''
        if method in {'kaplan_meier','cox_ph'}:features=['x','z'];target='duration';event='event'
        payload=apply_expansion_settings({'method':method,'features':features,'target':target,'event_column':event,'order_column':order,'group':'class','observation_unit':'independent','hyperparameters':{'n_estimators':10,'max_iter':50}},method)
        features=payload['features']
        response=client.post(f'/api/datasets/{dataset}/analysis',json=payload)
        assert response.status_code==200,response.text
        assert response.json()['method']==method
        # Same normal job contract as UI: all new methods must be reusable on boards.
        import time
        submitted=client.post(f'/api/datasets/{dataset}/analysis?background=true',json=payload)
        assert submitted.status_code==202,submitted.text
        job_id=submitted.json()['id']
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            job=client.get('/api/jobs/'+job_id).json()
            if job['status'] in {'succeeded','failed'}:break
            time.sleep(.01)
        assert job['status']=='succeeded',job
        restored=client.get('/api/analysis-runs/'+job_id)
        assert restored.status_code==200
        result=restored.json()['result']
        widgets=[]
        for view in ['summary']+(['table'] if result['tables'] else [])+(['plot'] if result['plot'] else []):
            widgets.append({'id':view,'kind':'analysis','datasetId':dataset,'runId':job_id,'view':view,'tableIndex':0,'placed':True,'config':{'kind':'bar','title':method,'x':features[0],'y':features[0]}})
        board=client.put('/api/dashboards/extended-board',json={'name':'Extended methods','widgets':widgets})
        assert board.status_code==200,board.text
        assert len(client.get('/api/dashboards').json()[0]['widgets'])==len(widgets)
        if result.get('simulation'):
            state=result['simulation'];scenario={'values':dict(zip(state['features'],state['baseline']))}
            preview=client.post('/api/analysis-runs/'+job_id+'/simulate',json=scenario)
            assert preview.status_code==200,preview.text
            saved=client.post(f'/api/datasets/{dataset}/analysis',json={**payload,'scenario_run_id':job_id,'scenario':scenario})
            assert saved.status_code==200,saved.text
            assert saved.json()['tables'][1]['title']=='Scenario prediction'



def test_search_does_not_train_on_holdout_labels(data):
    from sklearn.model_selection import train_test_split
    request=AnalysisConfig(method='ridge',features=['x','z'],target='y',tuning={'enabled':True,'folds':2,'trials':3})
    train,test=train_test_split(np.arange(len(data)),test_size=.25,random_state=42)
    original=run(data,request)
    altered=data.copy();altered.loc[test,'y']+=10000
    changed=run(altered,request)
    assert original['search']['best_parameters']==changed['search']['best_parameters']
    assert original['simulation']['coef']==pytest.approx(changed['simulation']['coef'])
    training=data.iloc[train][['x','z']]
    state=original['simulation'];conditioning=state['preconditioning']
    assert conditioning['anchor']==pytest.approx(training.min().tolist())
    assert conditioning['prescale']==pytest.approx((training.max()-training.min()).tolist())
    assert np.asarray(conditioning['anchor'])+np.asarray(conditioning['prescale'])*state['mean']==pytest.approx(training.mean().tolist())


def test_timestamp_forecast_keeps_calendar_units():
    frame=pd.DataFrame({'time':pd.date_range('2026-01-01',periods=60).astype('datetime64[us]'),'y':np.arange(60,dtype=float)})
    result=run(frame,AnalysisConfig(method='autoregression',features=['y'],order_column='time',hyperparameters={'lags':3,'horizon':2}))
    assert result['tables'][-1]['rows'][0]['order'].startswith('2026-03-02')


@pytest.mark.parametrize('estimator',[LogisticRegression(),HistGradientBoostingClassifier(max_iter=20)])
def test_multiclass_probability_parity(data,estimator):
    x=data[['x','z']];y=np.where(data.x<-.5,'a',np.where(data.x>.5,'b','c'))
    model=make_pipeline(StandardScaler(),estimator).fit(x,y)
    state=encode(model,x,['x','z'],'class',True)
    assert list(predict(state,[.2,.1])['probabilities'].values())==pytest.approx(model.predict_proba(pd.DataFrame([[.2,.1]],columns=x.columns))[0])


def test_shared_scenario_only_projects_selected_table(monkeypatch):
    from contextlib import nullcontext
    from app.cluster import shared_boards as shared
    monkeypatch.setattr(shared,'cluster_only',lambda:None)
    monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(None))
    monkeypatch.setattr(shared,'access',lambda *args,**kwargs:{'owner_subject':'owner','workspace':'space'})
    monkeypatch.setattr(shared,'widget_from',lambda *args:{'runId':'run','datasetId':'data','view':'table','tableIndex':1})
    monkeypatch.setattr(shared,'scope',lambda *args:nullcontext())
    tables=[{'title':'inputs','rows':[]},{'title':'predictions','rows':[{'prediction':2}]}]
    monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:{'kind':'analysis','status':'succeeded','created_at':'now','result':{'analysis':{'dataset_id':'data','method':'ridge','tables':tables,'simulation':{'private':'model state'},'parameters':{'private':'configuration'}}}})
    result=shared.analysis('grant','widget')['result']
    assert result['tables']==[tables[1]]
    assert 'simulation' not in result and 'parameters' not in result

@pytest.mark.parametrize('n',[5000,5001,6000,10001])
def test_km_plot_covers_complete_followup(n):
    frame=pd.DataFrame({'duration':np.arange(1,n+1),'event':np.ones(n)})
    result=run(frame,AnalysisConfig(method='kaplan_meier',target='duration',event_column='event'))
    points=result['plot']['data'];times=[p['x'] for p in points]
    assert len(points)==min(n+1,5000) and times==sorted(set(times))
    assert times[0]==0 and times[-1]==n and result['plot']['step']=='end'
    assert max(np.diff(times))<=np.ceil(n/4999)
    for point in points:assert point['value']==pytest.approx((n-point['x'])/n,abs=1e-10)
    assert result['used_rows']==n and result['tables'][0]['rows'][-1]['time']==n


def test_logistic_final_convergence_warning_is_retained(monkeypatch):
    import warnings
    from sklearn.exceptions import ConvergenceWarning
    original=LogisticRegression.fit
    def warn_fit(self,*args,**kwargs):
        fitted=original(self,*args,**kwargs)
        warnings.warn('deterministic final-fit diagnostic',ConvergenceWarning)
        return fitted
    monkeypatch.setattr(LogisticRegression,'fit',warn_fit)
    rng=np.random.default_rng(1);x=rng.normal(size=(100,2))
    frame=pd.DataFrame({'x':x[:,0],'z':x[:,1],'target':np.where(x[:,0]>0,'yes','no')})
    result=run(frame,AnalysisConfig(method='logistic_classification',features=['x','z'],target='target',alpha=100000,observation_unit='independent',hyperparameters={'max_iter':20}))
    assert any('Final model optimization did not converge' in note for note in result['notes'])
    assert result['evaluation']['evaluation_kind']=='holdout'


def test_search_fold_warnings_do_not_claim_final_fit_failure(monkeypatch,data):
    import warnings
    from sklearn.exceptions import ConvergenceWarning
    from app.features.analytics import supervised
    original=supervised.RandomizedSearchCV.fit
    def search_fit(self,*args,**kwargs):
        result=original(self,*args,**kwargs)
        warnings.warn('fold fixture',ConvergenceWarning)
        return result
    monkeypatch.setattr(supervised.RandomizedSearchCV,'fit',search_fit)
    result=run(data,AnalysisConfig(method='random_forest_classification',features=['x','z'],target='class',observation_unit='independent',hyperparameters={'n_estimators':10},tuning={'enabled':True,'folds':2,'trials':2}))
    assert any('search folds did not converge' in note for note in result['notes'])
    assert not any('Final model optimization did not converge' in note for note in result['notes'])
