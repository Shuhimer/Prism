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


def test_inference_menu_starts_with_normality_diagnostics():
    group=next(group for group in catalog()['categories'] if group['id']=='testing')
    assert group['methods'][:3]==['normality','dagostino_normality','anderson_normality']
    assert group['methods'][3:5]==['ttest','paired_t']


def test_foundational_models_precede_specialists_and_comparison_utilities():
    categories={group['id']:group['methods'] for group in catalog()['categories']}
    assert categories['prediction'][0]=='regression'
    assert categories['prediction'].index('ridge')<categories['prediction'].index('lasso')
    assert categories['prediction'][-1]=='regression_compare'
    assert categories['clustering'][:3]==['kmeans','minibatch_kmeans','agglomerative_clustering']
