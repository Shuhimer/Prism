import numpy as np
import pandas as pd
import pytest
from app import storage,sql_analysis
from app.analysis import AnalysisConfig
from ..support.analysis import apply_expansion_settings
from app.features.analytics.catalog import CATEGORIES
from app.features.analytics.preflight import check,CLASSIFIERS,REGRESSIONS,CHANGES,GROUPED
METHODS=[m for category in CATEGORIES for m in category['methods']]

@pytest.fixture(params=[('polars',False),('polars',True),('duckdb',False),('duckdb',True)],ids=['polars-complete','polars-missing','duckdb-complete','duckdb-missing'])
def dataset(tmp_path,monkeypatch,request):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    rng=np.random.default_rng(42);n=180;x=rng.normal(size=n);z=rng.normal(size=n)
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',request.param[0])
    if request.param[1]:x[[0,9]]=np.nan;z[[0,19]]=np.nan
    return storage.save('analysis-contract',pd.DataFrame({'x':x,'z':z,'w':rng.normal(size=n),'y':2*x+z+rng.normal(size=n),
        'group':np.where(np.arange(n)%2,'A','B'),'class':np.where(np.nan_to_num(x)>0,'positive','negative'),'order':np.arange(n),
        'duration':rng.exponential(10,size=n)+.1,'event':np.arange(n)%2,'a':(x>0).astype(int),'b':(x>0).astype(int)}))


def config(method):
    values=dict(method=method,features=['x','z'],hyperparameters={'n_estimators':10,'max_iter':30,'lags':3},observation_unit='independent')
    if method in REGRESSIONS|{'regression','regression_compare'}:values['target']='y'
    if method in CLASSIFIERS:values['target']='class'
    if method in GROUPED:values['group']='group'
    if method in CHANGES|{'autoregression'}:values.update(features=['w'] if method=='autoregression' else ['x'],order_column='order')
    if method=='ruptures':values.update(order_column='order',features=['w'])
    if method=='friedman':values['features']=['x','z','w']
    if method=='association_rules':values['features']=['a','b']
    if method in {'kaplan_meier','cox_ph'}:values.update(target='duration',event_column='event')
    return AnalysisConfig(**apply_expansion_settings(values,method))

@pytest.mark.parametrize('method',METHODS)
def test_every_catalog_method_validates_and_executes(dataset,method):
    spec=config(method)
    result=check(dataset['id'],spec)
    assert result['valid'],result
    result=sql_analysis.run(dataset['id'],spec)
    if result.get('column_results'):
        assert [entry['column'] for entry in result['column_results']]==spec.features
        assert all(entry['status']=='succeeded' and entry['result']['used_rows']>0 for entry in result['column_results'])
        assert result['used_rows'] is None
    else:assert result['used_rows']>0
    assert result['metrics'] or result['tables'] or result.get('plot')

@pytest.mark.parametrize('method',METHODS)
def test_every_method_explains_invalid_features_before_execution(dataset,method):
    result=check(dataset['id'],config(method).model_copy(update={'target':'group'} if method=='kaplan_meier' else {'features':['missing_column']} if method=='descriptive' else {'features':['group']}))
    assert not result['valid'] and result['errors']


def test_preflight_reports_parameter_bounds_without_job_submission(dataset):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as client:
        response=client.post(f"/api/datasets/{dataset['id']}/analysis/validate",json={'method':'kmeans','features':['x','z'],'k':1})
    assert response.status_code==200 and not response.json()['valid']
    assert any('k:' in error for error in response.json()['errors'])


def test_preflight_rejects_target_overlap_and_irregular_forecast(dataset):
    request=config('ridge').model_copy(update={'target':'x'})
    assert not check(dataset['id'],request)['valid']
    request=config('autoregression').model_copy(update={'order_column':'z'})
    assert not check(dataset['id'],request)['valid']


def test_explicit_sample_validation_uses_sample_rows(dataset):
    request=config('ridge').model_copy(update={'execution_mode':'sample','sample_size':10})
    result=check(dataset['id'],request)
    assert not result['valid'] and result['valid_rows']<=10
