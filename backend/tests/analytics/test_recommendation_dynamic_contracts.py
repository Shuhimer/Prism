"""Recommendations must not mark settings-incompatible cohorts as usable."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import rank
from app.features.analytics.additional.contracts import check_frame, parameters


def _column(name):
    return {'name': name, 'dtype': 'DOUBLE', 'numeric': True, 'unique': 100, 'missing': 0}


def _metric(values):
    values = np.asarray(values, dtype=float)
    return {
        'count': len(values), 'joint_count': len(values),
        'unique_count': len(np.unique(values)), 'std': float(values.std()),
        'min': float(values.min()), 'max': float(values.max()),
        'mean': float(values.mean()), 'non_binary': len(values),
    }


def _recommend(method, frame, params, *, target=''):
    features = [name for name in frame.columns if name != target]
    request = AnalysisConfig(method=method, features=[], target=target,
                             algorithm_parameters=params)
    columns = [_column(name) for name in frame.columns]
    stats = {name: _metric(frame[name]) for name in frame.columns}
    recommendation = rank(columns, stats, len(frame), request)
    selected = recommendation['selected']
    fit_request = request.model_copy(update={'features': selected})
    return recommendation, fit_request


@pytest.mark.parametrize(('method', 'rows', 'params', 'message'), [
    ('tsne', 25, {'perplexity': 30}, 'perplexity must be smaller'),
    ('umap', 10, {'neighbors': 15}, 'neighborhood size must be smaller'),
])
def test_recommendation_excludes_embedding_rows_below_requested_neighborhood(
        method, rows, params, message):
    frame = pd.DataFrame({'x': np.arange(rows, dtype=float)})
    recommendation, fit_request = _recommend(method, frame, params)
    fit_request = fit_request.model_copy(update={'features': ['x']})

    # Current rank selects x from catalog minimum_rows, but the estimator's
    # effective neighborhood limit rejects the exact same cohort.
    with pytest.raises(HTTPException, match=message):
        check_frame(frame[fit_request.features], fit_request, parameters(fit_request))
    assert recommendation['selected'] == []


def test_mutual_information_recommendation_respects_neighbors_less_than_rows():
    frame = pd.DataFrame({'x': np.arange(20, dtype=float),
                          'target': np.arange(20, dtype=float) ** 2})
    recommendation, fit_request = _recommend(
        'mutual_information', frame, {'neighbors': 20}, target='target')
    fit_request = fit_request.model_copy(update={'features': ['x']})

    with pytest.raises(HTTPException):
        check_frame(frame[fit_request.features + ['target']], fit_request,
                    parameters(fit_request))
    assert recommendation['selected'] == []


def test_spectral_recommendation_respects_distinct_complete_rows():
    # The individually varying x has 2 values, fewer than 3 requested clusters.
    frame = pd.DataFrame({'x': [0.0, 1.0] * 10})
    recommendation, fit_request = _recommend(
        'spectral_clustering', frame, {'clusters': 3, 'neighbors': 2, 'seed': 42})
    fit_request = fit_request.model_copy(update={'features': ['x']})

    with pytest.raises(HTTPException, match='distinct measured rows'):
        check_frame(frame[fit_request.features], fit_request, parameters(fit_request))
    assert recommendation['selected'] == []


def test_minibatch_recommendation_respects_cluster_count_below_rows():
    frame = pd.DataFrame({'x': np.arange(20, dtype=float)})
    recommendation, fit_request = _recommend(
        'minibatch_kmeans', frame,
        {'clusters': 20, 'batch_size': 128, 'max_iter': 100, 'seed': 42})
    fit_request = fit_request.model_copy(update={'features': ['x']})

    with pytest.raises(HTTPException, match='Cluster count must be below observations'):
        check_frame(frame[fit_request.features], fit_request, parameters(fit_request))
    assert recommendation['selected'] == []


def test_clustering_capacity_does_not_reject_two_binary_axes_with_four_joint_rows():
    frame = pd.DataFrame({'a': [0.0, 0.0, 1.0, 1.0] * 5,
                          'b': [0.0, 1.0, 0.0, 1.0] * 5})
    recommendation, fit_request = _recommend(
        'spectral_clustering', frame,
        {'clusters': 3, 'neighbors': 2, 'seed': 42})

    assert set(recommendation['selected']) == {'a', 'b'}
    check_frame(frame[recommendation['selected']],
                fit_request.model_copy(update={'features': recommendation['selected']}),
                parameters(fit_request.model_copy(update={'features': recommendation['selected']})))


def test_polynomial_recommendation_keeps_dimension_that_fits_training_terms():
    rows = 30
    frame = pd.DataFrame({f'x{i}': np.arange(rows, dtype=float) ** (i + 1)
                          for i in range(4)})
    frame['target'] = np.arange(rows, dtype=float) ** 2
    recommendation, fit_request = _recommend(
        'polynomial_regression', frame,
        {'degree': 3, 'interaction_only': False, 'test_size': 0.25, 'seed': 42},
        target='target')

    assert len(recommendation['selected']) == 3
    fitted = fit_request.model_copy(update={'features': recommendation['selected']})
    check_frame(frame[recommendation['selected'] + ['target']], fitted,
                parameters(fitted))


@pytest.mark.parametrize(('window_rows', 'expected'), [(49, []), (50, ['measure'])])
def test_forecast_recommendation_uses_window_rows_and_holdout_training_floor(
        window_rows, expected):
    rows = 100
    frame = pd.DataFrame({'measure': np.arange(rows, dtype=float),
                          'time': np.arange(rows, dtype=float)})
    request = AnalysisConfig(
        method='ets', features=[], order_column='time',
        algorithm_parameters={'window_rows': window_rows,
                              'holdout_fraction': 0.2})
    columns = [_column(name) for name in frame.columns]
    stats = {name: _metric(frame[name]) for name in frame.columns}
    recommendation = rank(columns, stats, rows, request)

    # ETS needs 40 training rows. With a 20% chronological holdout, the
    # requested contiguous window needs 50 observations to meet that floor.
    assert recommendation['selected'] == expected
