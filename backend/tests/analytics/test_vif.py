import json

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app import sql_analysis, storage
from app.analysis import AnalysisConfig, run
from app.features.analytics.approved_evidence import existing_tables, public_method_table
from app.features.analytics.preflight import check


def test_vif_agrees_with_auxiliary_regression_and_uses_common_complete_rows():
    x = np.array([-1., -1., 1., 1.])
    z = np.array([-1., 1., -1., 1.])
    frame = pd.DataFrame({'x': [*x, 0., np.inf], 'y': [*(2 * x + z + 7), np.nan, 0.]})
    result = run(frame, AnalysisConfig(method='vif', features=['y', 'x']))
    assert (result['used_rows'], result['dropped_rows']) == (4, 2)
    rows = result['tables'][0]['rows']
    assert [row['predictor'] for row in rows] == ['y', 'x']
    assert [row['vif_status'] for row in rows] == ['finite', 'finite']
    assert [row['vif'] for row in rows] == pytest.approx([5., 5.])


def test_vif_for_three_varying_predictors_matches_separate_auxiliary_regressions():
    rng = np.random.default_rng(123)
    values = rng.standard_normal((13, 3))
    values[:, 2] += 0.75 * values[:, 0] - 2.5 * values[:, 1] + 8
    frame = pd.DataFrame(values, columns=['a', 'b', 'c'])
    rows = run(frame, AnalysisConfig(method='vif', features=list(frame.columns)))['tables'][0]['rows']
    for index, row in enumerate(rows):
        target = values[:, index]
        peers = np.column_stack([np.ones(len(frame)), np.delete(values, index, axis=1)])
        residual = target - peers @ np.linalg.lstsq(peers, target, rcond=None)[0]
        centered = target - target.mean()
        assert row['vif_status'] == 'finite'
        assert row['vif'] == pytest.approx((centered @ centered) / (residual @ residual))


def test_vif_explains_dependence_for_a_saturated_cohort():
    frame = pd.DataFrame({'x': [1., 2.], 'y': [4., 6.]})
    result = run(frame, AnalysisConfig(method='vif', features=['x', 'y']))
    assert [row['vif_status'] for row in result['tables'][0]['rows']] == ['unbounded', 'unbounded']
    assert any('forces linear dependence in the selected cohort' in note for note in result['notes'])


def test_vif_preserves_constant_and_unbounded_statuses_without_obscuring_finite_predictors(tmp_path, monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE', raising=False)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    x = np.array([-1., -1., 1., 1.])
    z = np.array([-1., 1., -1., 1.])
    frame = pd.DataFrame({'x': x, 'x_copy': x, 'z': z, 'xz': 3 * x - 2 * z + 9,
                          'separate': x * z, 'fixed': 7.})
    dataset = storage.save('vif dependencies', frame)
    config = AnalysisConfig(method='vif', features=list(frame.columns))
    assert check(dataset['id'], config)['valid']
    result = sql_analysis.run(dataset['id'], config)
    json.dumps(result, allow_nan=False)
    rows = result['tables'][0]['rows']
    assert [row['vif_status'] for row in rows] == ['unbounded'] * 4 + ['finite', 'constant']
    assert all(row['vif'] is None for row in rows if row['vif_status'] != 'finite')
    assert rows[-2]['vif'] == pytest.approx(1.)
    assert public_method_table(result, 0) == result['tables'][0]
    assert existing_tables(result)[0] == result['tables']


def test_vif_retains_a_large_finite_value_and_handles_extreme_scales():
    x = np.array([-1., -1., 1., 1.])
    z = np.array([-1., 1., -1., 1.])
    frame = pd.DataFrame({'x': 1e308 * x, 'y': 1e-300 * (x + 1e-10 * z)})
    result = run(frame, AnalysisConfig(method='vif', features=['x', 'y']))
    rows = result['tables'][0]['rows']
    assert all(row['vif_status'] == 'finite' for row in rows)
    assert [row['vif'] for row in rows] == pytest.approx([1e20, 1e20], rel=1e-5)


@pytest.mark.parametrize('features', [[], ['x'], ['x', 'x', 'y'], ['x', 'text']])
def test_vif_requires_at_least_two_distinct_selected_numeric_columns(features):
    frame = pd.DataFrame({'x': [0, 1], 'y': [1, 2], 'text': ['a', 'b']})
    with pytest.raises(HTTPException) as error:
        run(frame, AnalysisConfig(method='vif', features=features))
    assert error.value.status_code == 422


def test_vif_requires_two_jointly_finite_rows():
    frame = pd.DataFrame({'x': [0., 1., np.nan], 'y': [np.nan, 1., 2.]})
    with pytest.raises(HTTPException, match='two common finite observations'):
        run(frame, AnalysisConfig(method='vif', features=['x', 'y']))
