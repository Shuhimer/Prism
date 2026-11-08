"""HDBSCAN actual-library references and density/noise scientific contracts."""
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.cluster import HDBSCAN
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import adjusted_rand_score
from threadpoolctl import threadpool_limits
from app.features.analytics import density_hierarchy as module


def request(**changes):
    h=dict(hdbscan_min_cluster_size=5,hdbscan_min_samples=0,hdbscan_selection_method='eom',hdbscan_allow_single_cluster=False,hdbscan_selection_epsilon=0.)
    h.update(changes)
    return SimpleNamespace(features=['a','b'],execution_mode='exact',persist_model=False,tuning=SimpleNamespace(enabled=False),scenario=None,scenario_run_id=None,hyperparameters=SimpleNamespace(**h))


def data():
    rng=np.random.default_rng(31)
    return np.r_[rng.normal([-3,0],.2,(50,2)),rng.normal([3,0],.2,(50,2)),[[0,5],[0,-5]]]


def execute(values,req=None):
    frame=pd.DataFrame(values)
    return module.run(frame,req or request(),list(frame),{})


@pytest.mark.parametrize('method,epsilon',[('eom',0),('leaf',0),('eom',.3)])
def test_independent_sklearn_reference_partitions_noise_strength(method,epsilon):
    values=data()*[100,.01]+[1000,7]
    req=request(hdbscan_selection_method=method,hdbscan_selection_epsilon=epsilon)
    result=execute(values,req)
    coordinates=module.validate_cohort(pd.DataFrame(values),req,[0,1]).scaled
    assert coordinates==pytest.approx(StandardScaler().fit_transform(values),abs=1e-11)
    # The declared brute backend can resolve boundary ties differently from
    # sklearn's auto neighbor tree; compare the actual backend on the same
    # independently checked standardized coordinates.
    with threadpool_limits(limits=1):
        expected=HDBSCAN(min_cluster_size=5,min_samples=5,cluster_selection_method=method,cluster_selection_epsilon=epsilon,n_jobs=1,copy=True,algorithm='brute').fit(coordinates)
    labels=np.array([-1 if p['group']=='Noise' else int(p['group'].split()[-1])-1 for p in result['plot']['data']])
    assert adjusted_rand_score(labels,expected.labels_)==1
    assert np.array_equal(labels==-1,expected.labels_==-1)
    assert [p['membership_strength'] for p in result['plot']['data']]==pytest.approx(expected.probabilities_,abs=1e-12)


def test_all_noise_and_allowed_constant_single_cluster():
    result=execute(np.arange(6).reshape(-1,1),request(hdbscan_min_cluster_size=10,hdbscan_min_samples=2))
    assert result['density_model']['cluster_count']==0 and result['density_model']['noise_count']==6
    assert result['used_rows']==6 and all(p['group']=='Noise' for p in result['plot']['data'])
    constant=execute(np.ones((10,1))*7,request(hdbscan_min_cluster_size=2,hdbscan_allow_single_cluster=True))
    assert constant['density_model']['cluster_count']==1
    assert constant['tables'][1]['rows'][0]['mean']==7
    assert all(p['y']==0 for p in constant['plot']['data'])


def test_minimum_samples_constraints_and_nofit_validation(monkeypatch):
    frame=pd.DataFrame({'x':[1.,2.,3.]})
    with pytest.raises(HTTPException):module.validate_cohort(frame,request(),['x'])
    monkeypatch.setattr(module.HDBSCAN,'fit',lambda *a:pytest.fail('preflight fit'))
    cohort=module.validate_cohort(frame,request(hdbscan_min_cluster_size=2),['x'])
    assert cohort.summary['effective_min_samples']==2
    assert cohort.summary['fitted_rows']==3


def test_large_translation_and_finite_extreme_projection():
    values=np.array([[0.,0.],[2.,1.],[4.,0.],[6.,1.]])
    req=request(hdbscan_min_cluster_size=2,hdbscan_min_samples=1)
    cohort=module.validate_cohort(pd.DataFrame(values+[1e16,0]),req,[0,1])
    assert cohort.scaled==pytest.approx(StandardScaler().fit_transform(values),abs=1e-14)
    result=execute(np.array([[-1.7e308],[-1.6e308],[1.6e308],[1.7e308]]),req)
    assert all(np.isfinite(p['x']) for p in result['plot']['data'])


def test_many_clusters_bounded_profiles_but_complete_plot():
    values=(np.repeat(np.arange(80)*10.,2)+np.tile([0.,.01],80)).reshape(-1,1)
    result=execute(values,request(hdbscan_min_cluster_size=2,hdbscan_min_samples=1,hdbscan_selection_method='leaf'))
    r=result['density_model']
    assert r['cluster_count']>50 and r['profiled_clusters']==50
    assert r['omitted_clusters']==r['cluster_count']-50
    assert r['profiled_members']+r['omitted_clustered_members']+r['noise_count']==len(values)
    assert len(result['tables'][0]['rows'])==50 and len(result['tables'][1]['rows'])==50
    assert len(result['plot']['data'])==result['used_rows']==len(values)
    assert not any(k in r for k in ['labels','probabilities','tree','children'])


@pytest.mark.parametrize('change',[{'hdbscan_min_cluster_size':1},{'hdbscan_min_samples':2001},{'hdbscan_selection_epsilon':float('nan')},{'hdbscan_selection_method':'unknown'}])
def test_invalid_settings(change):
    with pytest.raises(HTTPException):execute(data(),request(**change))


def test_missing_observations_and_budget_keep_noise_separate():
    values=data();values[0,0]=np.nan
    result=execute(values)
    r=result['density_model']
    assert result['dropped_rows']==1 and r['excluded_invalid_rows']==1
    assert result['used_rows']==r['fitted_rows']==len(values)-1
    assert r['noise_count']<=r['fitted_rows']
    with pytest.raises(HTTPException):execute(np.arange(2001).reshape(-1,1))


@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_public_both_engines_preflight_without_fit_source_counts(tmp_path,monkeypatch,engine):
    from app import analysis,sql_analysis,storage
    from app.features.analytics.preflight import check
    from app.query_models import CrossFilter
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'density.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    frame=pd.DataFrame(data(),columns=['a','b']);frame['group']=['x']*50+['y']*52
    frame.loc[0,'a']=np.nan
    dataset=storage.save('density',frame)
    req=analysis.AnalysisConfig(method='hdbscan',features=['a','b'],hyperparameters={'hdbscan_min_cluster_size':5})
    with monkeypatch.context() as context:
        context.setattr(module.HDBSCAN,'fit',lambda *a:pytest.fail('preflight fit'))
        assert check(dataset['id'],req)['valid']
    sql=sql_analysis.run(dataset['id'],req);direct=analysis.run(frame,req)
    assert sql['used_rows']==direct['used_rows']==101
    assert sql['density_model']['noise_count']==direct['density_model']['noise_count']
    assert sql['density_model']['source_rows']==102
    assert sql['density_model']['excluded_invalid_rows']==1
    filtered=sql_analysis.run(dataset['id'],req,[CrossFilter(column='group',operator='in',values=['x'])])
    assert filtered['source_rows']==50 and filtered['used_rows']==49


def test_current_runtime_leaf_positive_epsilon_guard_precedes_fitting(monkeypatch):
    req=request(hdbscan_selection_method='leaf',hdbscan_selection_epsilon=.1)
    monkeypatch.setattr(module.HDBSCAN,'fit',lambda *a:pytest.fail('unsupported runtime setting must reject before fitting'))
    with pytest.raises(HTTPException) as caught:execute(data(),req)
    assert 'leaf' in caught.value.detail.lower() and 'epsilon' in caught.value.detail.lower()


def test_library_type_error_returns_explicit_analysis_error(monkeypatch):
    def broken(*args):raise TypeError('only 0-dimensional arrays can be converted to Python scalars')
    monkeypatch.setattr(module.HDBSCAN,'fit',broken)
    with pytest.raises(HTTPException) as caught:execute(data())
    assert caught.value.status_code==422 and 'current-runtime compatibility' in caught.value.detail


@pytest.mark.parametrize('method,epsilon',[('eom',.1),('leaf',0.)])
def test_original_two_blob_browser_fixture_supported_combinations(method,epsilon):
    rng=np.random.default_rng(0)
    values=np.r_[rng.normal([-3,0],.1,(100,2)),rng.normal([3,0],.1,(100,2)),[[0,5],[0,-5],[8,8],[-8,-8]]]
    result=execute(values,request(hdbscan_selection_method=method,hdbscan_selection_epsilon=epsilon))
    assert result['used_rows']==204 and result['density_model']['cluster_count']>0
