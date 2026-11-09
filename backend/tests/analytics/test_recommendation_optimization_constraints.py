"""Persisted recommendations preserve LP/MILP constraint semantics."""
import numpy as np
import pandas as pd
import pytest

from app import storage
from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import recommend
from app.features.analytics.preflight import check


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')


def _constraint_frame(rows=12):
    return pd.DataFrame({
        'a': np.ones(rows),
        'b': np.arange(rows, dtype=float) % 4,
        'rhs': np.full(rows, 20.0),
        'relation': ['<='] * rows,
        'x': [np.nan] + list(np.arange(rows - 1, dtype=float)),
        'z': list(np.arange(rows - 1, dtype=float)) + [np.nan],
    })


def _request(method='linear_programming', *, objective=None, integers=None):
    return AnalysisConfig(
        method=method, features=[], target='rhs', group='relation',
        objective=objective or {}, integer_features=integers or [],
        algorithm_parameters={'direction': 'minimize'},
    )


def _saved(frame, name):
    return storage.save(name, frame)['id']


def test_declared_objective_selects_only_complete_constraint_columns_and_preflights():
    identifier = _saved(_constraint_frame(), 'declared objective')
    request = _request(objective={'a': 1.0, 'b': 2.0})

    result = recommend(identifier, request)
    assert result['selected'] == ['a', 'b']
    candidates = {item['column']: item for item in result['candidates']}
    assert candidates['a']['eligible'] and candidates['b']['eligible']
    assert 'complete_constraint_rows_required' in candidates['x']['reasons']
    assert 'complete_constraint_rows_required' in candidates['z']['reasons']
    assert request.objective == {'a': 1.0, 'b': 2.0}

    configured = request.model_copy(update={'features': result['selected']})
    checked = check(identifier, configured)
    assert checked['valid'], checked['errors']


@pytest.mark.parametrize('method,integers', [
    ('linear_programming', []),
    ('mixed_integer_programming', ['a']),
])
def test_empty_objective_is_explicitly_left_for_user_and_preflight_rejects(
        method, integers):
    identifier = _saved(_constraint_frame(), f'{method} empty objective')
    request = _request(method, integers=integers)

    result = recommend(identifier, request)
    assert result['selected']
    assert any('Choose objective coefficients' in warning for warning in result['warnings'])
    assert request.objective == {}
    assert request.integer_features == integers

    configured = request.model_copy(update={'features': result['selected']})
    checked = check(identifier, configured)
    assert not checked['valid']
    assert any('nonzero objective' in error for error in checked['errors'])


def test_declared_incomplete_decision_column_is_not_silently_dropped():
    identifier = _saved(_constraint_frame(), 'declared incomplete column')
    request = _request(objective={'x': 1.0})

    result = recommend(identifier, request)
    assert result['selected'] == []
    candidate = next(item for item in result['candidates'] if item['column'] == 'x')
    assert not candidate['eligible']
    assert 'complete_constraint_rows_required' in candidate['reasons']
    assert request.objective == {'x': 1.0}

    checked = check(identifier, request.model_copy(update={'features': ['x']}))
    assert not checked['valid']


def test_constant_complete_coefficients_remain_eligible_for_optimization():
    frame = _constraint_frame().drop(columns=['x', 'z'])
    identifier = _saved(frame, 'constant coefficient')
    request = _request(objective={'a': 1.0, 'b': 2.0})

    result = recommend(identifier, request)
    assert result['selected'] == ['a', 'b']
    candidate = next(item for item in result['candidates'] if item['column'] == 'a')
    assert candidate['eligible']
    assert 'constant' in candidate['reasons']
    configured = request.model_copy(update={'features': result['selected']})
    assert check(identifier, configured)['valid']


def test_constraint_row_limit_excludes_every_recommendation_and_preflight():
    identifier = _saved(_constraint_frame(5001).drop(columns=['x', 'z']), 'over row limit')
    request = _request(objective={'a': 1.0, 'b': 2.0})

    result = recommend(identifier, request)
    assert result['selected'] == []
    assert all('constraint_row_limit' in item['reasons']
               for item in result['candidates'] if item['column'] in {'a', 'b'})
    configured = request.model_copy(update={'features': ['a', 'b']})
    checked = check(identifier, configured)
    assert not checked['valid']


def test_constraint_scale_limit_excludes_declared_column_without_rewriting_objective():
    frame = _constraint_frame().drop(columns=['x', 'z'])
    frame.loc[0, 'a'] = 1e13
    identifier = _saved(frame, 'overscale coefficient')
    request = _request(objective={'a': 1.0, 'b': 2.0})

    result = recommend(identifier, request)
    assert result['selected'] == []
    candidate = next(item for item in result['candidates'] if item['column'] == 'a')
    assert not candidate['eligible']
    assert 'constraint_scale_required' in candidate['reasons']
    assert request.objective == {'a': 1.0, 'b': 2.0}

    checked = check(identifier, request.model_copy(update={'features': ['a', 'b']}))
    assert not checked['valid']
    assert any('absolute magnitude at most 1e12' in error for error in checked['errors'])
