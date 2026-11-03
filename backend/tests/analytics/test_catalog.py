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
    assert category_for('logistic_classification')=='prediction'
    assert category_for('ridge')=='prediction'
    assert category_for('not-a-method') is None


def test_catalog_http_route_precedes_run_lookup():
    with TestClient(app) as client:
        response=client.get('/api/analysis-runs/catalog')
    assert response.status_code==200
    assert response.json()==catalog()
