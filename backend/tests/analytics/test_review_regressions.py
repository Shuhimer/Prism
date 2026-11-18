import numpy as np
import pandas as pd
import pytest
from app import storage, sql_analysis, execution
from app.analysis import AnalysisConfig
from app.charts import ChartConfig
from app.query_models import CrossFilter


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')


def test_regression_preserves_small_unit_predictor():
    rng = np.random.default_rng(42)
    a, b = rng.normal(size=1000), rng.normal(size=1000)
    data = storage.save('units', pd.DataFrame({'large':a*1e9,'small':b,'constant':3.,'y':a+b}))
    result = sql_analysis.run(data['id'], AnalysisConfig(method='regression', features=['large','small','constant'], target='y'))
    coefficients = {r['feature']:r['coefficient'] for r in result['tables'][0]['rows']}
    assert coefficients['large'] == pytest.approx(1e-9)
    assert coefficients['small'] == pytest.approx(1)
    assert result['metrics'][0]['value'] == pytest.approx(1)
    assert result['metrics'][1]['value'] < 1e-10
    assert result['provenance']['seed'] == 42
    assert result['plot']['x_label'] == 'Actual: y'
    assert result['plot']['y_label'] == 'Prediction: y'
    assert all(point['x'] == pytest.approx(point['y'], abs=1e-10) for point in result['plot']['data'])


@pytest.mark.parametrize('engine', ['polars', 'duckdb'])
@pytest.mark.parametrize('kind', ['bar', 'stacked', 'box'])
def test_null_category_remains_distinct_and_click_selects_only_null(engine, kind, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    data = storage.save('categories', pd.DataFrame({'g':[None,None,'(결측)','(결측)','A','A'], 'v':[1,3,10,20,100,200]}))
    config = ChartConfig(kind=kind,x='g',y='v',group='g',aggregation='sum')
    result = execution.chart(data['id'],config)
    assert len(result['data']) == 3
    assert len({row['label'] for row in result['data']}) == 3
    null_choice = next(s for s in result['selections'] if s['conditions'][0]['values'] == [None])
    filtered = execution.chart(data['id'], ChartConfig(kind='bar',x='g',y='v',cross_filters=[CrossFilter(**c) for c in null_choice['conditions']]))
    assert filtered['source_rows'] == 2
    assert filtered['data'][0]['value'] == 4
    literal = execution.chart(data['id'], ChartConfig(kind='bar',x='g',y='v',cross_filters=[CrossFilter(column='g',operator='in',values=['(결측)'])]))
    assert literal['source_rows'] == 2
    assert literal['data'][0]['value'] == 30


def test_local_analysis_history_restores_saved_result_without_recomputation(monkeypatch):
    import time
    from fastapi.testclient import TestClient
    from app.main import app
    data = storage.save('history', pd.DataFrame({'x':[1,2,3,4,5],'y':[2,3,4,5,6]}))
    with TestClient(app) as client:
        initial = client.post(f"/api/datasets/{data['id']}/analysis?background=true", json={'method':'descriptive','features':['x']})
        assert initial.status_code == 202
        identifier = initial.json()['id']
        for _ in range(100):
            job = client.get('/api/jobs/'+identifier).json()
            if job['status'] in {'succeeded','failed'}: break
            time.sleep(.02)
        assert job['status'] == 'succeeded'
        monkeypatch.setattr(sql_analysis, 'run', lambda *_: pytest.fail('Restoration must not recompute'))
        listing = client.get('/api/analysis-runs', params={'dataset_id':data['id']}).json()
        assert listing[0]['id'] == identifier
        assert client.get('/api/analysis-runs', params={'dataset_id':data['id'],'offset':1}).json() == []
        restored = client.get('/api/analysis-runs/'+identifier)
        assert restored.status_code == 200
        assert restored.json()['result'] == job['result']['analysis']


@pytest.mark.parametrize('method',['ttest','anova'])
@pytest.mark.parametrize('label,missing',[('None',None),('nan',np.nan)])
def test_missing_group_does_not_join_literal_label(method,label,missing):
    from app.analysis import run
    result=run(pd.DataFrame({'value':[1.,2.,3.,4.,100.,200.], 'group':[label,label,'B','B',missing,missing]}),AnalysisConfig(method=method,features=['value'],group='group'))
    row=next(r for r in result['tables'][0]['rows'] if r['group']==label)
    assert row['count']==2 and row['mean']==1.5
    assert result['dropped_rows']==2


def test_correlation_preflight_accepts_pairwise_complete_observations():
    from app.features.analytics.preflight import check
    data=storage.save('pairwise',pd.DataFrame({'a':[1.,2.,3.,1.,2.,3.,None,None,None], 'b':[1.,2.,3.,None,None,None,1.,2.,3.], 'c':[None,None,None,1.,2.,3.,1.,2.,3.]}))
    result=check(data['id'],AnalysisConfig(method='correlation',features=['a','b','c']))
    assert result['valid'],result
    assert any('3 of 3' in w for w in result['warnings'])


def test_quantile_search_uses_requested_pinball_loss():
    from sklearn.linear_model import QuantileRegressor
    from app.features.analytics.supervised import fit
    rng=np.random.default_rng(42);x=pd.DataFrame({'x':rng.normal(size=60)});y=x['x']+rng.exponential(size=60)
    request=AnalysisConfig(method='quantile_regression',quantile=.9,tuning={'enabled':True,'folds':3,'trials':2})
    result={'tables':[],'notes':[]}
    fit(QuantileRegressor(quantile=.9,solver='highs'),x,y,request,result)
    assert result['search']['scoring']=='neg_mean_pinball_loss'
    assert result['search']['cv_score']<=0
