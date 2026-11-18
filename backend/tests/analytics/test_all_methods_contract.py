import numpy as np
import pandas as pd
import pytest
from app import storage,sql_analysis
from app.analysis import AnalysisConfig
from ..support.analysis import apply_expansion_settings
from app.features.analytics.catalog import CATEGORIES
from app.features.analytics.additional.catalog import METHODS as ADDITIONAL_METHODS
from app.features.analytics.preflight import check,CLASSIFIERS,REGRESSIONS,CHANGES,GROUPED
METHODS=[m for category in CATEGORIES for m in category['methods']]

@pytest.fixture(params=[('polars',False),('polars',True),('duckdb',False),('duckdb',True)],ids=['polars-complete','polars-missing','duckdb-complete','duckdb-missing'])
def dataset(tmp_path,monkeypatch,request):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    rng=np.random.default_rng(42);n=180;x=rng.normal(size=n);z=rng.normal(size=n)
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',request.param[0])
    if request.param[1]:x[[0,9]]=np.nan;z[[0,19]]=np.nan
    row=np.arange(n)
    mixed_group4=np.tile(np.array(['g1','g2','g3','g4']),n//4)
    group_offset=pd.Series(mixed_group4).map({'g1':-3.,'g2':-1.,'g3':1.,'g4':3.}).to_numpy()
    frame=pd.DataFrame({'x':x,'z':z,'w':rng.normal(size=n),'y':2*x+z+rng.normal(size=n),
        'group':np.where(row%2,'A','B'),'class':np.where(np.nan_to_num(x)>0,'positive','negative'),'order':row,
        'timestamp':pd.date_range('2020-01-01',periods=n,freq='D'),
        'duration':rng.exponential(10,size=n)+.1,'event':row%2,
        'a':(row%2==0).astype(int),'b':(row%3==0).astype(int),'rhs':np.full(n,10.),
        'relation':np.full(n,'<='),'mixed_group4':mixed_group4,
        'mixed_y':group_offset+2*np.nan_to_num(x)+rng.normal(0,.5,size=n),
        'pos_x':np.abs(np.nan_to_num(x))+.1,'pos_z':np.abs(np.nan_to_num(z))+.1})
    return storage.save('analysis-contract',frame)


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
    additional=ADDITIONAL_METHODS.get(method)
    if additional and additional['family']=='grouped':values['group']='group'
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
    result=check(dataset['id'],config(method).model_copy(update={'target':'group'} if method=='kaplan_meier' else {'features':['missing_column']} if method in {'descriptive','binomial_test','chi_square_gof'} else {'features':['group']}))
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
