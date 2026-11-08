"""Independent empirical mean-bootstrap inference references."""
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.features.analytics import bootstrap_mean as module


def request(method='percentile',seed=12,level=.95,**changes):
    args=dict(features=['x'],execution_mode='exact',persist_model=False,scenario_run_id=None,scenario=None,
        tuning=SimpleNamespace(enabled=False),observation_unit='independent',confidence_level=level,
        hyperparameters=SimpleNamespace(bootstrap_resamples=999,bootstrap_method=method,seed=seed))
    args.update(changes)
    return SimpleNamespace(**args)


def run(values,req=None):return module.run(pd.DataFrame({'x':values}),req or request(),['x'],{})


@pytest.mark.parametrize('method',['percentile','basic'])
def test_independent_numpy_empirical_resamples_and_interval(method):
    x=np.array([0.,1.,2.,4.,10.])
    req=request(method)
    means=x[np.random.default_rng(12).integers(0,len(x),size=(999,len(x)))].mean(axis=1)
    bounds=np.quantile(means,[.025,.975],method='linear')
    if method=='basic':bounds=2*x.mean()-bounds[::-1]
    r=run(x,req)['bootstrap_interval']
    assert [r['lower'],r['upper']]==pytest.approx(bounds,abs=1e-13)
    assert r['estimate']==pytest.approx(x.mean())
    assert r['quantile_method']=='linear' and r['coverage']=='pointwise'


def test_constant_mean_and_missing_rows():
    out=run([7.,7.,np.nan,7.,np.inf])
    r=out['bootstrap_interval']
    assert [r['estimate'],r['lower'],r['upper']]==[7.,7.,7.]
    assert r['constant'] and out['used_rows']==3 and out['dropped_rows']==2
    assert out['plot'] is None and len(out['tables'][0]['rows'])==1
    assert [m['label'] for m in out['metrics']]==['Mean estimate','CI lower','CI upper']
    assert all(m['value']==7 and m['status']=='finite' for m in out['metrics'])


def test_repeatability_levels_and_distinct_seed():
    values=np.random.default_rng(24).exponential(size=40)
    r=run(values)['bootstrap_interval']
    assert r==run(values)['bootstrap_interval']
    wider=run(values,request(level=.99))['bootstrap_interval']
    assert wider['lower']<=r['lower']<=r['upper']<=wider['upper']
    different=run(values,request(seed=13))['bootstrap_interval']
    assert [r['lower'],r['upper']]!=[different['lower'],different['upper']]


def test_exact_large_translation_and_extreme_opposite_values():
    base=run([0.,2.,4.,6.])['bootstrap_interval']
    shifted=run(np.array([0.,2.,4.,6.])+1e16)['bootstrap_interval']
    assert abs((float(shifted['lower_text'])-1e16)-base['lower'])<=2
    extreme=run([-1.7e308,-1.6e308,1.6e308,1.7e308])['bootstrap_interval']
    assert np.isfinite(extreme['estimate'])
    assert extreme['lower'] is None or np.isfinite(extreme['lower'])
    assert extreme['upper'] is None or np.isfinite(extreme['upper'])


@pytest.mark.parametrize('change',[{'observation_unit':'time'},{'observation_unit':'grouped'},{'execution_mode':'latest'},{'persist_model':True}])
def test_unsupported_designs(change):
    with pytest.raises(HTTPException):run([1,2,3],request(**change))


def test_minimum_and_no_resampling_preflight(monkeypatch):
    with pytest.raises(HTTPException):run([1])
    monkeypatch.setattr(np.random,'default_rng',lambda *a:pytest.fail('preflight resampled'))
    summary=module.validate_cohort(pd.DataFrame({'x':[1.,2.]}),request(),['x'])
    assert summary['selected_rows']==2


@pytest.mark.parametrize('method',['percentile','basic'])
def test_scipy_reference_interval(method):
    from scipy.stats import bootstrap
    x=np.array([0.,1.,3.,4.,8.,12.])
    expected=bootstrap((x,),np.mean,n_resamples=999,method=method,confidence_level=.95,rng=np.random.default_rng(12))
    result=run(x,request(method))['bootstrap_interval']
    assert [result['lower'],result['upper']]==pytest.approx([expected.confidence_interval.low,expected.confidence_interval.high],abs=1e-13)


def test_basic_support_not_clipped_and_overflow_status():
    result=run([0.,0.,0.,10.],request('basic'))['bootstrap_interval']
    assert result['lower']<0
    result=run([-1.7e308,1.7e308,1.7e308,1.7e308],request('basic'))['bootstrap_interval']
    assert result['upper'] is None and result['upper_status']=='overflow'
    assert float(result['upper_text'])==float('inf')


def test_joint_family_budget_survives_child_and_low_tail_warning():
    from app.features.analytics.bootstrap_policy import family_scope
    req=request(level=.999)
    with family_scope(30):
        output=run([1.,2.,3.],req)
    receipt=output['bootstrap_interval']
    assert receipt['resource_budget']['family_size']==30
    assert receipt['low_tail_resolution'] and receipt['tail_replicates']<1
    assert not any('p-value' in column.lower() or 'holm' in column.lower() for column in output['tables'][0]['columns'])


@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_public_frame_sql_and_no_resample_preflight(tmp_path,monkeypatch,engine):
    from app import analysis,sql_analysis,storage
    from app.features.analytics.preflight import check
    from app.query_models import CrossFilter
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'bootstrap.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    frame=pd.DataFrame({'x':[1.,2.,np.nan,4.,8.,10.],'cohort':['a']*3+['b']*3})
    dataset=storage.save('empirical mean',frame)
    req=analysis.AnalysisConfig(method='bootstrap_mean_ci',features=['x'],observation_unit='independent',hyperparameters={'bootstrap_resamples':999,'seed':12})
    with monkeypatch.context() as context:
        context.setattr(np.random,'default_rng',lambda *a:pytest.fail('preflight replacement draw'))
        assert check(dataset['id'],req)['valid']
    sql=sql_analysis.run(dataset['id'],req)
    direct=analysis.run(frame,req)
    assert sql['used_rows']==direct['used_rows']==5
    assert sql['bootstrap_interval']['estimate']==pytest.approx(direct['bootstrap_interval']['estimate'])
    assert sql['bootstrap_interval']['source_rows']==6
    assert sql['bootstrap_interval']['excluded_invalid_rows']==1
    filtered=sql_analysis.run(dataset['id'],req,[CrossFilter(column='cohort',operator='in',values=['b'])])
    assert filtered['source_rows']==filtered['used_rows']==3


@pytest.mark.parametrize('large',[1e16,1e308])
@pytest.mark.parametrize('method',['percentile','basic'])
def test_raw_replicate_means_do_not_cancel_small_value_tail(large,method):
    x=np.array([large,1.,1.])
    draws=x[np.random.default_rng(12).integers(0,3,size=(999,3))]
    expected=draws.sum(axis=1,dtype=np.longdouble)/3
    bounds=np.quantile(expected,[.025,.975])
    observed=x.sum(dtype=np.longdouble)/3
    if method=='basic':bounds=2*observed-bounds[::-1]
    receipt=run(x,request(method))['bootstrap_interval']
    if method=='percentile':assert receipt['lower']==1.
    for key,value in zip(['lower','upper'],bounds):
        assert receipt[key]==pytest.approx(float(value),rel=1e-14,abs=0)


def test_raw_mean_compensates_cancellation_and_sum_overflow():
    rows=np.array([[1e308,1.,-1e308],[1e308,1e308,1e308],[np.nextafter(0.,1.)]*3])
    means=module._mean_rows(rows)
    assert means[0]==pytest.approx(np.longdouble(1)/3)
    assert means[1]==pytest.approx(np.longdouble(1e308))
    assert means[2]==np.longdouble(np.nextafter(0.,1.))


def test_overflowing_sum_power_two_path_and_lossy_extreme_fallback():
    maximum=np.finfo(float).max
    rows=np.array([[maximum,maximum,maximum,maximum],[maximum,maximum,-maximum,-maximum],[maximum,maximum,np.nextafter(0.,1.),np.nextafter(0.,1.)]])
    means=module._mean_rows(rows)
    assert means[0]==np.longdouble(maximum)
    assert means[1]==0
    assert means[2]==pytest.approx(np.longdouble(maximum)/2)
