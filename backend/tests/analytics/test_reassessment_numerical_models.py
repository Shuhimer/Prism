"""Independent classical ANOVA/streamed OLS references, units and bounded SQL."""
import json
from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import analysis,sql_analysis,storage
from app.analysis import AnalysisConfig
from app.features.analytics.classical_anova import evaluate,run_sql as anova_sql
from app.features.analytics.mean_inference import summarize
from app.features.analytics.streamed_ols import fit_sql,prediction_sql,run as ols_sql
from app.features.analytics.simulation import predict
from app.main import app

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):monkeypatch.setattr(storage,'DB_PATH',tmp_path/'reassessment.sqlite')


def profile(frame):
    return {'rows':len(frame),'columns':[{'name':c,'numeric':pd.api.types.is_numeric_dtype(frame[c]),'dtype':'DOUBLE' if pd.api.types.is_numeric_dtype(frame[c]) else 'VARCHAR'} for c in frame]}

@pytest.mark.parametrize('factor,offset',[(1.,0.),(1e-200,0.),(1e200,0.),(1.,1e16)])
def test_classical_anova_matches_independent_common_affine_reference(factor,offset):
    groups=[np.array([0.,2.,4.,6.]),np.array([2.,4.,6.,8.]),np.array([8.,10.,12.,14.])]
    expected=stats.f_oneway(*groups)
    frame=pd.DataFrame({'g':np.repeat(['a','b','c'],4),'v':np.concatenate(groups)*factor+offset})
    request=AnalysisConfig(method='anova',features=['v'],group='g',execution_mode='exact')
    with duckdb.connect() as connection:
        connection.register('observed',frame)
        values=[analysis.run(frame,request),anova_sql(connection,'SELECT * FROM observed',request,profile(frame),{})]
    for value in values:
        assert value['anova_test']['statistic']==pytest.approx(expected.statistic,rel=2e-13)
        assert value['anova_test']['p_value']==pytest.approx(expected.pvalue,rel=2e-13)
        assert value['used_rows']==12 and value['dropped_rows']==0


def test_anova_exact_raw_means_and_zero_variance_states():
    frame=pd.DataFrame({'g':['a']*3+['b']*3,'v':[-1e308,1,1e308,-1e308,2,1e308]})
    request=AnalysisConfig(method='anova',features=['v'],group='g',execution_mode='exact')
    with duckdb.connect() as connection:
        connection.register('observed',frame)
        result=anova_sql(connection,'SELECT * FROM observed',request,profile(frame),{})
    means=result['tables'][0]['rows']
    assert means[0]['mean']==pytest.approx(1/3) and means[1]['mean']==pytest.approx(2/3)
    assert result['anova_test']['statistic_status']=='underflow'
    assert Decimal(result['anova_test']['statistic_text'])>0
    zero=evaluate([summarize([1.,1.]),summarize([2.,2.])],['a','b'])
    assert zero['test_status']=='unavailable_zero_within_variance'
    assert zero['statistic'] is None and zero['p_value'] is None
    with pytest.raises(HTTPException):evaluate([{'n':1},{'n':2}],['a','b'])


def test_streamed_ols_matches_independent_lstsq_and_scenario():
    rng=np.random.default_rng(72);x=rng.normal(size=(97,3));y=2*x[:,0]-3*x[:,1]+.5*x[:,2]+rng.normal(scale=.2,size=97)
    frame=pd.DataFrame(x,columns=['a','b','c']);frame['y']=y
    expected=np.linalg.lstsq(np.column_stack([np.ones(len(x)),x]),y,rcond=None)[0]
    request=AnalysisConfig(method='regression',features=['a','b','c'],target='y',execution_mode='exact')
    with duckdb.connect() as connection:
        connection.register('observed',frame)
        fit=fit_sql(connection,'SELECT * FROM observed',request.features,'y')
        assert fit['coefficients']==pytest.approx(expected[1:],rel=1e-12,abs=1e-12)
        assert fit['intercept']==pytest.approx(expected[0],abs=1e-12)
        _,expression=prediction_sql(fit,request.features)
        actual=np.array(connection.execute(f'SELECT {expression} FROM observed').fetchall()).ravel()
        assert actual==pytest.approx(np.column_stack([np.ones(len(x)),x])@expected,rel=1e-12,abs=1e-12)
        result=ols_sql(connection,'SELECT * FROM observed',profile(frame),request)
    for point in result['plot']['data'][:10]:
        assert np.isfinite(point['x']) and np.isfinite(point['y'])
    assert result['evaluation']['train_rows']+result['evaluation']['test_rows']==97
    assert all(c['evaluation']['evaluation_id']==result['evaluation']['evaluation_id'] for c in result['diagnostics'].values())


def test_extreme_identity_ols_is_finite_and_portable_scenario():
    frame=pd.DataFrame({'x':[-1e308,-.5e308,0,.5e308,1e308]});frame['y']=frame.x
    request=AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact')
    with duckdb.connect() as connection:
        connection.register('observed',frame)
        result=ols_sql(connection,'SELECT * FROM observed',profile(frame),request)
    assert result['metrics'][0]['value']==1 and result['metrics'][1]['value']==0
    assert result['tables'][0]['rows'][1]['coefficient']==1
    assert predict(result['simulation'],[.5e308])['prediction']==.5e308
    assert result['used_rows']==5
    json.dumps(analysis.clean(result),allow_nan=False)


def test_ols_tiny_residual_inside_enormous_target_range_is_not_zero():
    frame=pd.DataFrame({'x':[-1e308,-.5e308,0,.5e308,1e308],'y':[-1e308,-.5e308,1e-300,.5e308,1e308]})
    request=AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact')
    with duckdb.connect() as connection:
        connection.register('observed',frame)
        result=ols_sql(connection,'SELECT * FROM observed',profile(frame),request)
    expected=float(Decimal('8e-301')/Decimal(5).sqrt())
    assert result['metrics'][1]['value']==pytest.approx(expected,rel=1e-12,abs=0)
    assert result['metrics'][1]['status']=='finite'


def test_ols_unrepresentable_raw_coefficient_retains_normalized_prediction():
    x=np.linspace(-2,2,21)*1e-200;y=np.linspace(-2,2,21)*1e200
    frame=pd.DataFrame({'x':x,'y':y})
    request=AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact')
    with duckdb.connect() as connection:
        connection.register('observed',frame)
        fit=fit_sql(connection,'SELECT * FROM observed',['x'],'y')
        result=ols_sql(connection,'SELECT * FROM observed',profile(frame),request)
    assert fit['coefficients']==[None] and fit['coefficient_statuses']==['overflow']
    assert result['metrics'][0]['value']==pytest.approx(1.)
    assert result['tables'][0]['rows'][1]['coefficient_status']=='overflow'
    assert predict(result['simulation'],[1e-200])['prediction']==pytest.approx(1e200)

@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_actual_api_preflight_and_execution_extreme_anova_and_ols(monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    with TestClient(app) as client:
        frame=pd.DataFrame({'g':['a']*3+['b']*3,'v':[-1e308,0,1e308,-.8e308,1,.8e308]})
        saved=storage.save('Extreme ANOVA',frame)
        config={'method':'anova','features':['v'],'group':'g','execution_mode':'exact'}
        checked=client.post(f'/api/datasets/{saved["id"]}/analysis/validate',json=config)
        assert checked.status_code==200 and checked.json()['valid'],checked.text
        result=client.post(f'/api/datasets/{saved["id"]}/analysis',json=config)
        assert result.status_code==200,result.text
        assert result.json()['anova_test']['n']==6
        frame=pd.DataFrame({'x':[-1e308,-.5e308,0,.5e308,1e308]});frame['y']=frame.x
        saved=storage.save('Extreme OLS',frame)
        result=client.post(f'/api/datasets/{saved["id"]}/analysis',json={'method':'regression','features':['x'],'target':'y','execution_mode':'exact'})
        assert result.status_code==200,result.text
        assert result.json()['metrics'][0]['value']==1.
