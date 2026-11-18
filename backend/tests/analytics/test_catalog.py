from typing import get_args
from fastapi.testclient import TestClient
from app.analysis import AnalysisConfig
from app.features.analytics.catalog import catalog, category_for
from app.main import app


def test_catalog_covers_every_executable_method_exactly_once():
    categories=catalog()['categories']
    methods=[method for group in categories for method in group['methods']]
    assert len(methods)==len(set(methods))
    assert set(methods)==set(get_args(AnalysisConfig.model_fields['method'].annotation))
    assert category_for('logistic_classification')=='classification'
    assert category_for('ridge')=='prediction'
    assert category_for('not-a-method') is None


def test_catalog_http_route_precedes_run_lookup():
    with TestClient(app) as client:
        response=client.get('/api/analysis-runs/catalog')
    assert response.status_code==200
    assert response.json()==catalog()


def test_methodology_facets_overlap_without_duplicating_navigation():
    value=catalog();facets={facet['id']:facet for facet in value['methodology']['facets']}
    assert len(value['categories'])==12 and len(facets)==14
    assert category_for('normality')==category_for('bootstrap_mean_ci')=='testing'
    assert category_for('pca')=='dimension_reduction'
    assert category_for('association_rules')=='patterns'
    assert category_for('ruptures')=='anomalies'
    assert 'pca' in facets['eda']['methods'] and 'pca' in facets['features']['methods']
    assert 'ruptures' in facets['time_series']['methods'] and 'ruptures' in facets['anomaly']['methods']
    assert not facets['causal']['supported'] and not facets['agentic']['methods']


def test_generated_client_taxonomy_and_order_are_current():
    import importlib.util
    from pathlib import Path
    root=Path(__file__).resolve().parents[3]
    spec=importlib.util.spec_from_file_location('update_analysis_catalog',root/'scripts/update_analysis_catalog.py')
    generator=importlib.util.module_from_spec(spec);spec.loader.exec_module(generator)
    for path,content in generator.outputs().items():assert path.read_text()==content,str(path)


def test_inference_menu_keeps_shapiro_first_then_basic_tests():
    group=next(group for group in catalog()['categories'] if group['id']=='testing')
    assert group['methods'][:5]==['normality','onesample_t','ttest','paired_t','anova']
    assert group['methods'].index('welch_anova')==group['methods'].index('anova')+1
    category_start=group['methods'].index('chi_square')
    assert group['methods'][category_start:category_start+3]==['chi_square','chi_square_gof','fisher_exact']
    assert all(group['methods'].index(method)<group['methods'].index('hotelling') for method in ['binomial_test','sign_test','chi_square_gof'])
    assert group['methods'].index('bartlett')>group['methods'].index('levene')
    assert group['methods'][-1]=='hotelling'


def test_foundational_models_precede_specialists_and_comparison_utilities():
    categories={group['id']:group['methods'] for group in catalog()['categories']}
    assert categories['prediction'][:5]==['regression','polynomial_regression','ridge','lasso','elasticnet']
    assert categories['prediction'].index('ridge')<categories['prediction'].index('bayesian_ridge')
    assert categories['prediction'].index('elasticnet')<categories['prediction'].index('gam')
    assert categories['prediction'].index('random_forest_regression')<categories['prediction'].index('mixed_effects')
    assert categories['prediction'].index('poisson_regression')<categories['prediction'].index('mixed_effects')
    assert categories['prediction'][-1]=='regression_compare'
    assert categories['classification'].index('gaussian_naive_bayes')<categories['classification'].index('svm_classification')
    assert categories['classification'].index('random_forest_classification')<categories['classification'].index('gradient_boosting_classification')
    assert categories['clustering'][:3]==['kmeans','agglomerative_clustering','dbscan']
    assert categories['temporal'][0]=='seasonal_decompose' and categories['temporal'][-1]=='garch'
    assert categories['temporal'].index('holt_winters')<categories['temporal'].index('arima')
    assert categories['temporal'].index('ets')<categories['temporal'].index('arima')
    assert categories['anomalies'][:3]==['iqr_outliers','robust_zscore','isolation_forest']
    assert categories['anomalies'].index('cusum')<categories['anomalies'].index('ruptures')
    assert categories['anomalies'].index('pettitt')<categories['anomalies'].index('ruptures')
    assert categories['dimension_reduction'].index('pca')<categories['dimension_reduction'].index('kernel_pca')
    assert categories['dimension_reduction'].index('truncated_svd')<categories['dimension_reduction'].index('fast_ica')
    assert categories['dimension_reduction'].index('nmf')<categories['dimension_reduction'].index('tsne')
    assert categories['dimension_reduction'].index('fast_ica')<categories['dimension_reduction'].index('umap')
