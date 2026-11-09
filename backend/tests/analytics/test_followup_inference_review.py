"""R04 independent API questions beyond the pure scientific tests."""
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi.testclient import TestClient
from app import storage
from app.main import app
from ..support.analysis_jobs import complete


@pytest.fixture
def api(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'inference-review.sqlite')
    with TestClient(app,raise_server_exceptions=False) as client:yield client


def execute(client,frame,config):
    dataset=storage.save('R04 statistical API reference',frame)['id']
    checked=client.post(f'/api/datasets/{dataset}/analysis/validate',json=config)
    assert checked.status_code==200,checked.text
    assert checked.json()['valid'],checked.json()
    response=client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config)
    assert response.status_code in {200,202},response.text
    job=complete(client,response)
    return job['result']['analysis']


@pytest.mark.parametrize('engine',['duckdb','polars'])
@pytest.mark.parametrize('method',['onesample_t','paired_t','ttest'])
@pytest.mark.parametrize('level',[.9,.99])
def test_api_intervals_independent_scipy_and_parameter_receipt(api,monkeypatch,engine,method,level):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    a=np.array([1.,2.,4.,7.,10.,14.]);b=np.array([0.,1.,3.,4.,9.,11.])
    frame=pd.DataFrame({'a':a,'b':b,'g':['A']*3+['B']*3})
    config={'method':method,'features':['a','b'] if method=='paired_t' else ['a'],'confidence_level':level,'null_mean':2.,'execution_mode':'exact'}
    if method=='ttest':config['group']='g'
    expected=stats.ttest_rel(a,b) if method=='paired_t' else stats.ttest_ind(a[:3],a[3:],equal_var=False) if method=='ttest' else stats.ttest_1samp(a,2.)
    result=execute(api,frame,config);receipt=result['mean_inference'];ci=expected.confidence_interval(level)
    assert receipt['confidence_level']==level and receipt['coverage']=='pointwise'
    assert [receipt['ci_lower'],receipt['ci_upper']]==pytest.approx([ci.low,ci.high],rel=1e-11)
    assert receipt['statistic']==pytest.approx(expected.statistic)
    assert receipt['p_value']==pytest.approx(expected.pvalue)
    assert all(next(m for m in result['metrics'] if m['label']==label)['value']==receipt[key] for label,key in [('t','statistic'),('CI lower','ci_lower'),('CI upper','ci_upper')])
    if method=='paired_t':assert receipt['direction']=='first_minus_second' and receipt['estimate']==pytest.approx(np.mean(a-b))


@pytest.mark.parametrize('method',['onesample_t','paired_t'])
def test_minimum_two_degenerate_empirical_interval_is_saved_api_result(api,method):
    frame=pd.DataFrame({'a':[7.,7.],'b':[3.,3.]})
    result=execute(api,frame,{'method':method,'features':['a','b'] if method=='paired_t' else ['a'],'confidence_level':.9})
    receipt=result['mean_inference']
    assert receipt['n_first']==2 and receipt['test_status']=='unavailable_zero_variance'
    assert receipt['statistic'] is None and receipt['p_value'] is None
    assert receipt['ci_lower']==receipt['ci_upper']==(4 if method=='paired_t' else 7)


def test_hotelling_api_clinical_null_reordering_rank_and_mathematical_boundary(api):
    frame=pd.DataFrame({'pressure':[110.,130.,125.],'cholesterol':[180.,205.,220.]})
    null={'pressure':120.,'cholesterol':200.}
    cfg={'method':'hotelling','features':list(null),'null_mean_by_feature':null,'execution_mode':'exact'}
    r=execute(api,frame,cfg)['hotelling']
    x=frame.to_numpy();delta=x.mean(axis=0)-np.array([120.,200.]);cov=np.cov(x,rowvar=False)
    t2=3*(delta@np.linalg.solve(cov,delta));F=t2/4
    assert r['n']==3 and r['p']==r['rank']==2 and r['df2']==1
    assert r['statistic']==pytest.approx(t2) and r['p_value']==pytest.approx(stats.f.sf(F,2,1))
    reversed=execute(api,frame,{**cfg,'features':list(null)[::-1]})['hotelling']
    assert reversed['statistic']==pytest.approx(r['statistic'])
    assert [row['reference_mean'] for row in reversed['features']]==[200,120]
    dataset=storage.save('bad covariance',pd.DataFrame({'a':[0.,1.,2.],'b':[0.,2.,4.]}))['id']
    checked=api.post(f'/api/datasets/{dataset}/analysis/validate',json={'method':'hotelling','features':['a','b']}).json()
    assert not checked['valid'] and any('singular' in error.lower() for error in checked['errors'])
    dataset=storage.save('map validation',frame)['id']
    for invalid in [{},{'pressure':120},{'pressure':120,'cholesterol':200,'extra':0}]:
        checked=api.post(f'/api/datasets/{dataset}/analysis/validate',json={**cfg,'null_mean_by_feature':invalid}).json()
        assert not checked['valid']


def test_pacf_api_native_calendar_window_and_constant_status(api):
    from scipy.linalg import toeplitz
    x=np.random.default_rng(9).normal(size=20)
    frame=pd.DataFrame({'time':pd.date_range('2024-01-01',periods=20,freq='MS'),'y':x})
    dataset=storage.save('calendar PACF',frame)['id']
    config={'kind':'pacf','x':'time','y':'y','series_window_rows':12,'series_grid':'calendar','pacf_lags':40}
    response=api.post(f'/api/datasets/{dataset}/chart',json=config)
    assert response.status_code==200,response.text
    result=response.json();r=result['pacf'];z=x[-12:]-x[-12:].mean()
    covariance=np.array([z[k:]@z[:12-k]/12 for k in range(11)])
    expected=[1.]+[np.linalg.solve(toeplitz(covariance[:k]),covariance[1:k+1])[-1] for k in range(1,11)]
    assert [row['value'] for row in result['data']]==pytest.approx(expected,abs=1e-12)
    assert r['selected_rows']==12 and r['effective_lags']==10 and r['cohort']['source_rows']==20
    assert r['cohort']['older_rows']==8 and r['reference_band']['kind']=='pointwise_white_noise_reference'
    assert result['selections']==[]
    constant=storage.save('constant PACF',frame.assign(y=7.))['id']
    response=api.post(f'/api/datasets/{constant}/chart',json=config)
    assert response.status_code==200,response.text
    assert response.json()['pacf']['status']=='unavailable_constant'


def test_streamed_welch_extreme_source_does_not_fail_before_stable_summary(api,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','duckdb')
    frame=pd.DataFrame({'x':[-1.7e308,1.7e308,-1.6e308,1.6e308],'g':['A','A','B','B']})
    result=execute(api,frame,{'method':'ttest','features':['x'],'group':'g','execution_mode':'exact','confidence_level':.9})
    assert result['mean_inference']['estimate']==0
    assert result['mean_inference']['p_value']==1


def test_streamed_welch_registered_source_uses_stable_summary_before_raw_std(monkeypatch):
    from app import sql_analysis
    from app.analysis import AnalysisConfig
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','duckdb')
    source="SELECT * FROM (VALUES (-1.7e308::DOUBLE,'A'),(1.7e308::DOUBLE,'A'),(-1.6e308::DOUBLE,'B'),(1.6e308::DOUBLE,'B')) t(x,g)"
    profile={'rows':4,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True},{'name':'g','dtype':'VARCHAR','numeric':False}]}
    cfg=AnalysisConfig(method='ttest',features=['x'],group='g',execution_mode='exact',confidence_level=.9)
    result=sql_analysis._run('registered-native-source',cfg,source_override=source,profile_override=profile)
    assert result['mean_inference']['estimate']==0 and result['mean_inference']['p_value']==1


def test_streamed_welch_signed_group_means_preserve_small_cancellation_residue(monkeypatch):
    from app import sql_analysis
    from app.analysis import AnalysisConfig
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','duckdb')
    source="SELECT *FROM(VALUES(-1e308::DOUBLE,'A'),(1::DOUBLE,'A'),(1e308::DOUBLE,'A'),(-1e308::DOUBLE,'B'),(2::DOUBLE,'B'),(1e308::DOUBLE,'B'))t(x,g)"
    profile={'rows':6,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True},{'name':'g','dtype':'VARCHAR','numeric':False}]}
    config=AnalysisConfig(method='ttest',features=['x'],group='g',execution_mode='exact')
    result=sql_analysis._run('registered-native-source',config,source_override=source,profile_override=profile)
    assert result['mean_inference']['estimate']==pytest.approx(-1/3,rel=1e-14,abs=0)
