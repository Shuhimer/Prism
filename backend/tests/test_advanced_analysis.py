import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from app.analysis import AnalysisConfig, run
from app.advanced_analysis import METHODS,REGRESSIONS,CHANGES

@pytest.fixture
def frame():
    rng=np.random.default_rng(42)
    a=rng.normal(size=80);b=rng.normal(size=80);c=rng.normal(size=80)
    return pd.DataFrame({'a':a,'b':b,'c':c,'target':3*a-2*b+rng.normal(scale=.1,size=80),'order':np.arange(80),'group':['A']*40+['B']*40})

def config(method):
    features=['a','b']
    if method in CHANGES or method in {'onesample_t','levene'}:features=['a']
    if method=='friedman' or method=='hotelling':features=['a','b','c']
    return AnalysisConfig(method=method,features=features,target='target',group='group',order_column='order',alpha=.01)

@pytest.mark.parametrize('method',sorted(METHODS))
def test_every_method_completes_with_finite_results(frame,method):
    result=run(frame,config(method))
    assert result['method']==method
    assert result['used_rows']==80
    assert result['metrics']
    assert all(item['value'] is not None and np.isfinite(item['value']) for item in result['metrics'])
    if method in REGRESSIONS:
        assert result['plot']['x_label']=='실제 목표 값'
        assert len(result['plot']['data'])==20

@pytest.mark.parametrize('method',['onesample_t','paired_t','wilcoxon','levene','friedman','kendall'])
def test_reference_statistics(frame,method):
    value=run(frame,config(method))
    refs={
        'onesample_t':lambda:stats.ttest_1samp(frame.a,0),
        'paired_t':lambda:stats.ttest_rel(frame.a,frame.b),
        'wilcoxon':lambda:stats.wilcoxon(frame.a,frame.b,method='approx',correction=True),
        'levene':lambda:stats.levene(frame.a[:40],frame.a[40:],center='median'),
        'friedman':lambda:stats.friedmanchisquare(frame.a,frame.b,frame.c),
        'kendall':lambda:stats.kendalltau(frame.a,frame.b),
    }
    assert next(m['value'] for m in value['metrics'] if m['label']=='p-value')==pytest.approx(refs[method]().pvalue)

@pytest.mark.parametrize('method',sorted(CHANGES))
def test_shift_boundary_and_order_invariance(method):
    frame=pd.DataFrame({'a':[0.]*40+[10.]*40,'order':np.arange(80)})
    first=run(frame,config(method));shuffled=run(frame.sample(frac=1,random_state=5),config(method))
    assert first['metrics']==shuffled['metrics']
    assert first['metrics'][1]['value']==40
    assert first['tables'][0]['rows'][0]['first_after']=='40'

@pytest.mark.parametrize('method',sorted(CHANGES))
def test_shift_rejects_ambiguous_order_and_sample(frame,method):
    request=config(method)
    with pytest.raises(HTTPException):run(frame,request.model_copy(update={'execution_mode':'sample'}))
    frame.loc[1,'order']=0
    with pytest.raises(HTTPException):run(frame,request)


def test_hotelling_reference_and_singular_rejection(frame):
    result=run(frame,config('hotelling'))
    x=frame[['a','b','c']].to_numpy();mean=x.mean(axis=0)
    expected=len(x)*mean@np.linalg.solve(np.cov(x,rowvar=False),mean)
    assert result['metrics'][0]['value']==pytest.approx(expected)
    frame['c']=frame.a+frame.b
    with pytest.raises(HTTPException):run(frame,config('hotelling'))

@pytest.mark.parametrize('method',sorted(METHODS))
def test_all_api_projection_paths(tmp_path,monkeypatch,frame,method):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'advanced.sqlite3')
    with TestClient(app) as client:
        response=client.post('/api/datasets',files={'file':('data.csv',frame.to_csv(index=False).encode())})
        assert response.status_code==200,response.text
        response=client.post(f'/api/datasets/{response.json()["id"]}/analysis',json=config(method).model_dump())
        assert response.status_code==200,response.text
        assert response.json()['method']==method


def test_ridge_training_preprocessing_matches_independent_pipeline(frame):
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_squared_error
    xtrain,xtest,ytrain,ytest=train_test_split(frame[['a','b']],frame.target,test_size=.25,random_state=42)
    expected=make_pipeline(StandardScaler(),Ridge(alpha=.01)).fit(xtrain,ytrain).predict(xtest)
    result=run(frame,config('ridge'))
    assert result['metrics'][1]['value']==pytest.approx(np.sqrt(mean_squared_error(ytest,expected)))


def test_temporal_shift_preserves_boundary():
    frame=pd.DataFrame({'a':[0.]*20+[5.]*20,'order':pd.date_range('2025-01-01',periods=40,freq='h',tz='UTC')})
    result=run(frame.sample(frac=1,random_state=1),config('pettitt'))
    assert result['metrics'][1]['value']==20
    assert '2025-01-01 20:00:00' in result['tables'][0]['rows'][0]['first_after']
