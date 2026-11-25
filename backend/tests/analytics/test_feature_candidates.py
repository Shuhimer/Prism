import numpy as np
import pandas as pd
import pytest
from app import storage
from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import recommend, rank

@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def test_profiles_all_columns_and_ranks_quality_not_source_order():
    rng=np.random.default_rng(6)
    frame=pd.DataFrame({f'early_{i}':[np.nan]*80+list(range(20)) for i in range(35)})
    frame['best_last']=rng.normal(size=100);frame['record_id']=np.arange(100)
    frame['constant']=3;frame['text']='label';frame['nonfinite']=np.inf
    data=storage.save('wide',frame)
    result=recommend(data['id'],AnalysisConfig(method='pca'))
    assert len(result['candidates'])==40
    assert result['selected'][0]=='best_last'
    assert 'constant' not in result['selected'] and 'nonfinite' not in result['selected']
    by_name={c['column']:c for c in result['candidates']}
    assert by_name['best_last']['std']==pytest.approx(frame['best_last'].std())
    assert by_name['early_0']['count']==20
    assert by_name['nonfinite']['count']==0
    assert 'identifier_like' in by_name['record_id']['reasons']
    assert not by_name['text']['eligible']


def test_method_limits_and_binary_semantics():
    data=storage.save('methods',pd.DataFrame({'continuous':np.arange(100)/7,'a':[0,1]*50,'b':[1,0]*50,'rare':[1]+[0]*99}))
    assert len(recommend(data['id'],AnalysisConfig(method='normality'))['selected'])==4
    assert len(recommend(data['id'],AnalysisConfig(method='paired_t'))['selected'])==2
    rules=recommend(data['id'],AnalysisConfig(method='association_rules'))
    assert set(rules['selected'])=={'a','b'}
    assert 'binary_required' in next(c for c in rules['candidates'] if c['column']=='continuous')['reasons']
    assert 'insufficient_support' in next(c for c in rules['candidates'] if c['column']=='rare')['reasons']


@pytest.mark.parametrize(('method', 'hyperparameters'), [
    ('pca', {'pca_components': 3}),
    ('pls_regression', {'components': 3}),
])
def test_requested_components_require_enough_predictors(method, hyperparameters):
    columns={'x':range(40),'z':np.arange(40)**2}
    target='y' if method=='pls_regression' else ''
    if target:columns[target]=np.arange(40)**3
    data=storage.save('two predictors',pd.DataFrame(columns))
    result=recommend(data['id'],AnalysisConfig(method=method,target=target,
                                              hyperparameters=hyperparameters))
    assert result['minimum_features']==3
    assert result['selected']==[]


def test_mutual_information_recommendation_keeps_all_eligible_candidates():
    rng=np.random.default_rng(99)
    names=[f'x{i:02}' for i in range(65)]
    data=storage.save('wide information screen',pd.DataFrame(rng.normal(size=(40,66)),columns=['target',*names]))
    result=recommend(data['id'],AnalysisConfig(method='mutual_information',target='target'))
    assert set(result['selected'])==set(names)
    assert len(result['candidates'])==66


def test_regression_comparison_reserves_four_rows_beyond_predictor_count():
    from app.features.analytics.preflight import check

    frame = pd.DataFrame(np.random.default_rng(31).normal(size=(12, 11)),
                         columns=['target', *(f'x{i}' for i in range(10))])
    dataset = storage.save('short regression comparison', frame)['id']
    request = AnalysisConfig(method='regression_compare', target='target', observation_unit='independent')

    result = recommend(dataset, request)
    assert len(result['selected']) == 8
    assert check(dataset, request.model_copy(update={'features': result['selected']}))['valid']


def test_target_missingness_counts_and_stale_roles():
    data=storage.save('target',pd.DataFrame({'target':[np.nan]*80+list(range(20)),'good':range(100),'disjoint':list(range(20))+[np.nan]*80,'order':range(100)}))
    regression=recommend(data['id'],AnalysisConfig(method='ridge',target='target',order_column='order'))
    items={c['column']:c for c in regression['candidates']}
    assert items['good']['joint_count']==20
    assert not items['target']['eligible'] and not items['disjoint']['eligible']
    assert items['order']['eligible'] # Unused time-series config must not affect regression.
    temporal=recommend(data['id'],AnalysisConfig(method='cusum',order_column='order'))
    assert 'order' not in temporal['selected']


def test_wide_regression_interactions_recommendation_uses_requested_model():
    from app.cluster import operations
    from app.features.analytics.preflight import check

    frame=pd.DataFrame(np.random.default_rng(12).normal(size=(160,41)),columns=[*(f'x{i}' for i in range(40)),'y'])
    data=storage.save('Wide interaction candidates',frame)
    request=AnalysisConfig(method='regression',target='y',hyperparameters={'regression_interactions':True})
    result=operations.execute('analysis_candidates',{'identifier':data['id'],'spec':request.model_dump()})['value']
    assert len(result['candidates'])==41
    assert result['minimum_features']==2
    assert len(result['selected'])==result['maximum_features']==8
    assert 'y' not in result['selected']
    assert check(data['id'],request.model_copy(update={'features':result['selected']}))['valid']
    ordinary=recommend(data['id'],AnalysisConfig(method='regression',target='y'))
    assert len(ordinary['selected'])==30


@pytest.mark.parametrize(('mode','rows','upper'),[('exact',40,7),('sample',100,4)])
def test_regression_interaction_recommendation_respects_training_partition(mode,rows,upper):
    from app.features.analytics.preflight import check

    frame=pd.DataFrame(np.random.default_rng(12).normal(size=(rows,9)),columns=[*(f'x{i}' for i in range(8)),'y'])
    data=storage.save('Limited interaction training rows',frame)
    request=AnalysisConfig(method='regression',target='y',execution_mode=mode,sample_size=20,
                           hyperparameters={'regression_interactions':True,'test_size':.4})
    result=recommend(data['id'],request)
    assert 2<=len(result['selected'])<=upper
    assert len(result['selected'])==result['maximum_features']
    assert check(data['id'],request.model_copy(update={'features':result['selected']}))['valid']


def test_regression_interaction_recommendation_checks_shared_finite_rows():
    frame=pd.DataFrame({'a':[*range(8),*([np.nan]*8)],'b':[*([np.nan]*8),*range(8)],'y':range(16)})
    data=storage.save('Disjoint interaction data',frame)
    request=AnalysisConfig(method='regression',target='y',hyperparameters={'regression_interactions':True})
    result=recommend(data['id'],request)
    assert [(item['column'],item['joint_count']) for item in result['candidates'] if item['eligible']]==[('a',8),('b',8)]
    assert result['minimum_features']==2
    assert result['maximum_features']==0
    assert result['selected']==[]


def test_scale_invariance_ties_independent_of_column_order_and_survival_roles():
    columns=[{'name':n,'numeric':True,'dtype':'DOUBLE','unique':20,'missing':0} for n in ['z','a']]
    metric={'count':20,'joint_count':20,'unique_count':20,'std':2.,'min':0.,'max':10.,'mean':5.,'non_binary':10}
    first=rank(columns,{n:metric for n in ['z','a']},20,AnalysisConfig(method='normality'))
    scaled={**metric,'std':2000.,'max':10000.,'mean':5000.}
    second=rank(list(reversed(columns)),{'a':scaled,'z':metric},20,AnalysisConfig(method='normality'))
    assert first['selected']==second['selected']==['a','z']
    survival=rank(columns,{'a':metric,'z':metric},20,AnalysisConfig(method='kaplan_meier',target='z',event_column='a'))
    assert survival['selected']==[]
    assert survival['minimum_features']==survival['maximum_features']==0


def test_local_and_cluster_job_dispatch_and_pins(monkeypatch):
    from app import jobs
    from app.cluster import operations,repository
    from app.features.datasets.api import analysis_candidates
    data=storage.save('job',pd.DataFrame({'x':range(12),'y':range(12)}))
    assert 'analysis_candidates' in repository.KINDS
    assert jobs.dataset_references('analysis_candidates',(data['id'],AnalysisConfig(method='normality')))=={'identifier':data['id']}
    import json,time
    response=analysis_candidates(data['id'],AnalysisConfig(method='normality'),None)
    job=json.loads(response.body)
    for _ in range(100):
        job=jobs.get(job['id'])
        if job['status'] in {'succeeded','failed'}:break
        time.sleep(.02)
    assert job['status']=='succeeded',job
    assert len(job['result']['value']['selected'])==2
    result=operations.execute('analysis_candidates',{'identifier':data['id'],'spec':{'method':'normality'}})
    assert result['value']['selected']==job['result']['value']['selected']


from app.features.analytics.catalog import CATEGORIES
@pytest.mark.parametrize('method',[m for category in CATEGORIES for m in category['methods']])
def test_every_catalog_method_has_a_bounded_deterministic_policy(method):
    columns=[{'name':n,'numeric':True,'dtype':'DOUBLE','unique':2,'missing':0} for n in ['x','y','z','target','group','order','event']]
    metric={'count':100,'joint_count':100,'unique_count':2,'std':.5,'min':0.,'max':1.,'mean':.5,'non_binary':0}
    spec=AnalysisConfig(method=method,target='target',group='group',order_column='order',event_column='event')
    result=rank(columns,{c['name']:metric for c in columns},100,spec)
    assert len(result['selected'])<=result['maximum_features']<=30
    assert result['selected']==rank(list(reversed(columns)),{c['name']:metric for c in columns},100,spec)['selected']


def test_seasonal_recommendation_ignores_stale_composite_order_columns():
    frame=pd.DataFrame({'time':pd.date_range('2026-01-01',periods=100),'measure':np.arange(100,dtype=float),'old_tie':[np.nan]*90+list(range(10))})
    source=storage.save('seasonal roles',frame)
    spec=AnalysisConfig(method='seasonal_decompose',order_column='time',order_columns=['time','old_tie'])
    result=recommend(source['id'],spec)
    measured=next(c for c in result['candidates'] if c['column']=='measure')
    assert measured['joint_count']==100
    assert result['selected']==['measure']
