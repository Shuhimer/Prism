import numpy as np
import pandas as pd
import pytest
from scipy import stats
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check
from app.features.analytics.scope import NORMALITY_WARNING,policy

@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')

@pytest.mark.parametrize('n',[5000,5001,10000])
def test_normality_extended_boundary_and_pvalue_warning(n):
    values=np.random.default_rng(4).normal(size=n)
    frame=pd.DataFrame({'x':np.r_[values,np.nan,np.inf],'unused':np.nan})
    spec=AnalysisConfig(method='normality',features=['x','unused'])
    batch=run(frame,spec)
    assert batch['column_results'][1]['status']=='failed'
    result=batch['column_results'][0]['result']
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',UserWarning);expected=stats.shapiro(values)
    assert result['used_rows']==n and result['dropped_rows']==2
    assert result['metrics'][1]['value']==pytest.approx(expected.pvalue)
    assert (NORMALITY_WARNING in result['notes'])==(n>5000)
    source=storage.save('normality',frame);validation=check(source['id'],spec)
    assert validation['valid'] and validation['column_checks'][0]['valid_rows']==n
    assert not validation['column_checks'][1]['valid']
    assert (NORMALITY_WARNING in validation['warnings'])==(n>5000)

def test_large_normality_population_is_sampled_reproducibly_and_scoped():
    source=storage.save('large',pd.DataFrame({'x':np.random.default_rng(5).normal(size=120000)}))
    exact=AnalysisConfig(method='normality',features=['x'],execution_mode='exact')
    assert not check(source['id'],exact)['valid']
    spec=exact.model_copy(update={'execution_mode':'sample','sample_size':10000})
    assert check(source['id'],spec)['valid']
    first=sql_analysis.run(source['id'],spec);second=sql_analysis.run(source['id'],spec)
    assert first['metrics']==second['metrics']
    assert first['execution_scope']['population_rows']==120000
    assert first['execution_scope']['sampled_rows']==first['used_rows']==10000
    assert first['execution_scope']['sampling_method']=='uniform'
    small=storage.save('small',pd.DataFrame({'x':range(30)}))
    assert sql_analysis.run(small['id'],spec)['used_rows']==30

@pytest.mark.parametrize('method',['normality','dbscan','lof','svr','quantile_regression'])
def test_ten_thousand_row_methods_offer_a_working_sample(method):
    rng=np.random.default_rng(9);source=storage.save('limits',pd.DataFrame({'x':rng.normal(size=10001),'z':rng.normal(size=10001),'y':rng.normal(size=10001)}))
    request=AnalysisConfig(method=method,features=['x','z'],target='y',execution_mode='exact')
    result=check(source['id'],request)
    assert not result['valid'] and result['scope']['sample_limit']==10000
    sampled=request.model_copy(update={'execution_mode':'sample','sample_size':10000})
    assert check(source['id'],sampled)['valid']

def test_ecdf_sample_avoids_distinct_value_plot_limit():
    source=storage.save('ecdf',pd.DataFrame({'x':range(10001)}))
    request=AnalysisConfig(method='ecdf',features=['x'],execution_mode='exact')
    checked=check(source['id'],request)
    assert checked['valid'] and checked['automatic_selection']['selected_rows']==10001
    assert policy(request)['streamed'] and policy(request)['sample_limit']==100000
    full=sql_analysis.run(source['id'],request)
    assert full['used_rows']==10001 and not full['sampled']
    assert full['automatic_selection']==checked['automatic_selection']
    assert full['plot']['distribution']['mode']=='binned' and full['plot']['distribution']['approximate']
    assert sum(point['count'] for point in full['plot']['data'])==10001
    sampled=request.model_copy(update={'execution_mode':'sample','sample_size':5000})
    checked_sample=check(source['id'],sampled)
    assert checked_sample['valid'] and checked_sample['automatic_selection']['selected_rows']==5000
    result=sql_analysis.run(source['id'],sampled)
    assert result['used_rows']==5000 and result['source_rows']==10001 and result['sampled']
    assert result['automatic_selection']==checked_sample['automatic_selection']
    assert result['distribution_diagnostic']['source_sampling'] and result['distribution_diagnostic']['cohort_scope']=='explicit_uniform_sample'
    assert result['plot']['distribution']['mode']=='exact' and not result['plot']['distribution']['approximate']
    assert len([point for point in result['plot']['data'] if not point['synthetic']])==5000
    assert sum(point['count'] for point in result['plot']['data'])==5000 and result['plot']['data'][-1]['value']==1

@pytest.mark.parametrize('method',['cusum','pettitt','autoregression','kaplan_meier','cox_ph'])
def test_ordered_and_survival_limits_do_not_recommend_random_sampling(method):
    request=AnalysisConfig(method=method,features=['x'],order_column='time',target='duration',event_column='event',execution_mode='exact')
    source=storage.save('ordered',pd.DataFrame({'x':range(100001),'time':range(100001),'duration':range(1,100002),'event':1}))
    result=check(source['id'],request)
    assert not result['valid']
    assert result['scope']['sampling']==(method in {'kaplan_meier','cox_ph'})
    assert any('sample' in e.lower() or 'sampling' in e.lower() for e in result['errors'])

def test_tuning_and_catalog_expose_execution_limits():
    from app.features.analytics.catalog import catalog
    request=AnalysisConfig(method='random_forest_regression',tuning={'enabled':True})
    assert policy(request)['sample_limit']==20000
    assert catalog()['execution_scopes']['normality']['sample_limit']==10000
    assert policy(AnalysisConfig(method='correlation',correlation='pearson'))['streamed']
    assert not policy(AnalysisConfig(method='correlation',correlation='spearman'))['streamed']
