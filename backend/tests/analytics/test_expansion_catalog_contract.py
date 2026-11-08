"""Expansion contracts protect existing numeric gates and full-source execution."""
from typing import get_args
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage, sql_analysis
from app.analysis import AnalysisConfig, run
from app.charts import ChartConfig
from app.features.analytics.catalog import catalog
from app.features.analytics.feature_policy import feature_policy
from app.features.analytics.feature_candidates import rank
from app.features.analytics.preflight import check
from app.features.analytics.scope import policy
from app.features.visualization.contracts import catalog as chart_catalog, selection_roles, validate
from app.main import app

BASELINE42=frozenset('logistic_classification random_forest_classification gradient_boosting_classification autoregression association_rules kaplan_meier cox_ph regression_compare descriptive correlation ttest anova regression kmeans dbscan pca isolation_forest ecdf qq normality mannwhitney kruskal lof onesample_t paired_t wilcoxon levene friedman hotelling kendall ridge lasso elasticnet huber quantile_regression random_forest_regression gradient_boosting_regression svr pls_regression cusum pettitt ruptures'.split())

@pytest.fixture(autouse=True)
def isolated_catalog(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def test_catalog_expansion_is_method_specific():
    methods=get_args(AnalysisConfig.model_fields['method'].annotation)
    assert len(BASELINE42)==42 and BASELINE42<=set(methods)
    assert {'chi_square','mcnemar'}<=set(methods)
    assert catalog()['feature_policies']['chi_square']['mode']=='categorical_pair'
    assert policy(AnalysisConfig(method='chi_square'))=={'source_limit':None,'valid_limit':None,'sample_limit':None,'sampling':False,'streamed':True,'tuning_limit':None}
    assert catalog()['parameter_controls']['methods']['chi_square']=={'hyperparameters':[],'settings':[]}
    for method in BASELINE42:
        assert feature_policy(method)['mode']!='categorical_pair'
    meta=next(c for c in chart_catalog()['charts'] if c['kind']=='ecdf')
    assert not meta['x_required'] and meta['distribution_contract']['exact_distinct_limit']==5000
    config=ChartConfig(kind='ecdf',y='v',group='g')
    validate(config,{'v':'DOUBLE','g':'VARCHAR'})
    assert selection_roles(config,{'v':'DOUBLE','g':'VARCHAR'})==[('v','range'),('g','in')]


def test_categorical_recommendation_does_not_use_numeric_spread():
    cols=[{'name':'a','numeric':False,'dtype':'VARCHAR','unique':2,'missing':0},{'name':'b','numeric':True,'dtype':'DOUBLE','unique':2,'missing':0}]
    stats={'a':{'count':10,'unique_count':2},'b':{'count':10,'unique_count':2,'min':0,'max':1,'std':.5}}
    result=rank(cols,stats,10,AnalysisConfig(method='chi_square'))
    assert all(c['eligible'] for c in result['candidates'])
    assert result['candidates'][0]['score']==result['candidates'][1]['score']
    assert not rank(cols,stats,10,AnalysisConfig(method='correlation'))['candidates'][-1]['eligible']


def test_categorical_preflight_route_preserves_numeric_method_gates():
    source=storage.save('categories',pd.DataFrame({'a':['A','A','B','B']*4,'b':['X','Y','X','Y']*4}))
    with TestClient(app) as client:
        good=client.post(f"/api/datasets/{source['id']}/analysis/validate",json={'method':'chi_square','features':['a','b']}).json()
        bad=client.post(f"/api/datasets/{source['id']}/analysis/validate",json={'method':'correlation','features':['a','b']}).json()
        missing=client.post(f"/api/datasets/{source['id']}/analysis/validate",json={'method':'chi_square'}).json()
    assert good['valid'] and good['valid_rows']==16
    assert not bad['valid'] and not missing['valid']
    for method in BASELINE42:
        if method!='descriptive':
            assert not check(source['id'],AnalysisConfig(method=method,features=['a','b']))['valid'],method


def test_large_full_aggregate_never_enters_frame_sampler(monkeypatch):
    def no_raw(*args,**kwargs):
        raise AssertionError('Categorical aggregate must not collect raw input')
    monkeypatch.setattr(sql_analysis,'run_frame',no_raw)
    import app.features.analytics.adaptive as adaptive
    monkeypatch.setattr(adaptive,'prepare_sql',no_raw)
    profile={'rows':120004,'columns':[{'name':'a','numeric':False,'dtype':'VARCHAR'},{'name':'b','numeric':False,'dtype':'VARCHAR'}]}
    source="SELECT CASE WHEN i%2=0 THEN 'A' ELSE 'B' END AS a, CASE WHEN i%3=0 THEN 'X' ELSE 'Y' END AS b FROM range(120004) t(i)"
    result=sql_analysis._run('unused',AnalysisConfig(method='chi_square',features=['a','b']),source_override=source,profile_override=profile)
    assert result['source_rows']==result['used_rows']==120004 and not result['sampled']
    assert result['automatic_selection']['selected_rows']==120004
    assert sum(len(t['rows']) for t in result['tables'])<=40
    import json
    assert source not in json.dumps(result)
