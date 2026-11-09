"""A one-dimensional model stays one-dimensional through fitting and storage."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from app import analysis, execution, models, sql_analysis, storage
from app.analysis import AnalysisConfig
from app.features.analytics.feature_policy import feature_policy
from app.features.analytics.preflight import check
from app.query_models import TableQuery


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'one-dimension.sqlite')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY', raising=False)
    x = np.r_[np.linspace(-4, -2, 32), np.linspace(2, 5, 32)]
    frame = pd.DataFrame({'x': x, 'z': x * .7 + np.sin(x), 'private_note': 'not a predictor'})
    return storage.save('one-dimensional models', frame)['id'], frame


def spec(method, **changes):
    return AnalysisConfig(method=method, features=['x'], k=2, min_samples=3,
                          execution_mode='exact', hyperparameters={'pca_components': 1,
                          'seed': 17, 'n_estimators': 20}, **changes)


@pytest.mark.parametrize('method', ['kmeans', 'dbscan', 'pca', 'isolation_forest', 'lof'])
@pytest.mark.parametrize('adapter', ['frame', 'source'])
def test_one_dimension_preflight_fit_and_honest_strip(source, method, adapter):
    identifier, frame = source
    request = spec(method)
    assert feature_policy(method)['minimum'] == 1
    checked = check(identifier, request)
    assert checked['valid'], checked
    result = analysis.run(frame, request) if adapter == 'frame' else sql_analysis.run(identifier, request)
    assert result['used_rows'] == len(frame)
    assert len(result['plot']['data']) == len(frame)
    assert all(point['y'] == 0 for point in result['plot']['data'])
    assert result['projection']['y_display_only'] is True
    assert result['projection']['coordinate_count'] == 1
    assert result['plot']['x_label'] == ('PC1' if method == 'pca' else 'x')
    assert 'not a measured variable' in result['plot']['y_label']
    if method != 'pca':
        assert [point['x'] for point in result['plot']['data']] == pytest.approx(frame.x)
    else:
        assert result['projection']['axes'] == ['PC1']
        assert len(result['tables'][0]['rows']) == 1


def test_one_component_pca_keeps_all_predictors_and_matches_reference(source):
    identifier, frame = source
    request = AnalysisConfig(method='pca', features=['x', 'z'], execution_mode='exact',
                             hyperparameters={'pca_components': 1})
    expected = PCA(n_components=1).fit_transform(StandardScaler().fit_transform(frame[['x', 'z']]))[:, 0]
    for result in [analysis.run(frame, request), sql_analysis.run(identifier, request)]:
        scores = np.array([point['x'] for point in result['plot']['data']])
        assert abs(np.corrcoef(scores, expected)[0, 1]) == pytest.approx(1)
        assert scores.std() == pytest.approx(expected.std())
        assert all(point['y'] == 0 for point in result['plot']['data'])
        assert {row['feature'] for row in result['tables'][0]['rows']} == {'x', 'z'}
        assert 'PC2' not in result['tables'][0]['columns']


@pytest.mark.parametrize('method', ['kmeans', 'dbscan', 'pca', 'isolation_forest'])
def test_portable_single_feature_model_and_full_row_outputs(source, method):
    identifier, frame = source
    trained = models.train(identifier, spec(method))
    artifact = models.get(trained['model_id'])['artifact']
    assert artifact['features'] == ['x']
    output = execution.query(trained['output_dataset_id'], TableQuery(limit=100))
    assert len(output['rows']) == len(frame)
    assert all(row['analysis_status'] == 'predicted' for row in output['rows'])
    if method == 'pca':
        assert len(artifact['parameters']['components']) == 1
        assert 'analysis_PC1' in output['columns'] and 'analysis_PC2' not in output['columns']
    if method != 'dbscan':
        predicted = models.predict(trained['model_id'], identifier)
        replay = execution.query(predicted['id'], TableQuery(limit=100))
        assert len(replay['rows']) == len(frame)
        columns = [name for name in output['columns'] if name.startswith('analysis_') and name != 'analysis_status']
        for column in columns:
            assert [row[column] for row in replay['rows']] == pytest.approx([row[column] for row in output['rows']])


def test_component_count_does_not_invent_unrequested_axes(source):
    identifier, _ = source
    request = AnalysisConfig(method='pca', features=['x'], hyperparameters={'pca_components': 2})
    assert not check(identifier, request)['valid']
    with pytest.raises(HTTPException) as error:
        sql_analysis.run(identifier, request)
    assert error.value.status_code == 422
