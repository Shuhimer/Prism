import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from app.analysis import run, AnalysisConfig

def test_ecdf_ties_and_step():
    value=run(pd.DataFrame({'x':[1,1,2,4,np.nan]}),AnalysisConfig(method='ecdf',features=['x']))
    assert value['plot']['step']=='end'
    assert [r['value'] for r in value['plot']['data']]==[.5,.75,1]
    assert value['used_rows']==4

@pytest.mark.parametrize('method',['mannwhitney','kruskal'])
def test_rank_tests_match_scipy(method):
    a=[1,2,3,4,5];b=[3,4,6,7,9]
    result=run(pd.DataFrame({'x':a+b,'group':['A']*5+['B']*5}),AnalysisConfig(method=method,features=['x'],group='group'))
    expected=stats.mannwhitneyu(a,b,alternative='two-sided',method='asymptotic') if method=='mannwhitney' else stats.kruskal(a,b)
    assert result['metrics'][1]['value']==pytest.approx(expected.pvalue)


def test_normality_and_qq():
    data=np.random.default_rng(42).normal(size=100)
    result=run(pd.DataFrame({'x':data}),AnalysisConfig(method='normality',features=['x']))
    assert result['metrics'][0]['value']==pytest.approx(stats.shapiro(data).statistic)
    result=run(pd.DataFrame({'x':data}),AnalysisConfig(method='qq',features=['x']))
    assert len(result['plot']['data'])==100


def test_lof_detects_isolated_point():
    data=np.random.default_rng(42).normal(scale=.1,size=(100,2));data=np.vstack([data,[20,20]])
    result=run(pd.DataFrame(data,columns=['x','y']),AnalysisConfig(method='lof',features=['x','y'],contamination=.05))
    assert result['tables'][0]['rows'][-1]['label']==-1
    assert result['used_rows']==101

@pytest.mark.parametrize('method,size',[('normality',5001),('ecdf',5001),('lof',10001)])
def test_bounds_are_explicit(method,size):
    with pytest.raises(HTTPException):run(pd.DataFrame({'x':np.arange(size),'y':np.arange(size)}),AnalysisConfig(method=method,features=['x','y']))

@pytest.mark.parametrize('method',['ecdf','qq','normality','mannwhitney','kruskal','lof'])
def test_api_saved_result_and_dataset_projection(tmp_path,monkeypatch,method):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'analysis.sqlite3')
    with TestClient(app) as client:
        body='x,y,g\n'+''.join(f'{i},{i*i},{"A" if i<10 else "B"}\n' for i in range(20))
        response=client.post('/api/datasets',files={'file':('data.csv',body.encode())})
        assert response.status_code==200,response.text
        response=client.post(f'/api/datasets/{response.json()["id"]}/analysis',json={'method':method,'features':['x','y'],'group':'g'})
        assert response.status_code==200,response.text
        assert response.json()['method']==method
