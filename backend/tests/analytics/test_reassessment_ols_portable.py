"""Portable OLS reuses the same stable full-source fitting primitive."""
import pandas as pd
import pytest

from app import execution, models, sql_analysis, storage
from app.analysis import AnalysisConfig
from app.query_models import TableQuery


def test_finite_extreme_identity_can_be_analyzed_saved_and_predicted(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'portable-extreme.sqlite')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY', raising=False)
    x = [-1.e308, -.5e308, 0., .5e308, 1.e308]
    identifier = storage.save('representable extreme OLS', pd.DataFrame({'x': x, 'y': x}))['id']
    result = sql_analysis.run(identifier, AnalysisConfig(method='regression', features=['x'], target='y',
                              execution_mode='exact', persist_model=True))
    artifact = models.get(result['model_id'])['artifact']
    assert artifact['parameters']['coefficients'] == pytest.approx([1.])
    assert artifact['parameters']['intercept'] == pytest.approx(0.)
    assert artifact['training']['used_rows'] == len(x)
    for dataset in [result['output_dataset_id'], models.predict(result['model_id'], identifier)['id']]:
        rows = execution.query(dataset, TableQuery(limit=20))['rows']
        assert [row['analysis_prediction'] for row in rows] == pytest.approx(x)
        assert all(row['analysis_status'] == 'predicted' for row in rows)
