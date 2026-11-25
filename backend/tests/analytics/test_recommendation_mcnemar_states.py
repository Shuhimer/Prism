"""Persisted McNemar recommendations must preserve shared typed state coding."""
import numpy as np
import pandas as pd
import pytest

from app import storage
from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import recommend
from app.features.analytics.mcnemar import category_token
from app.features.analytics.preflight import check


def _persist(tmp_path, monkeypatch, frame, name):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / f'{name}.sqlite')
    monkeypatch.delenv('DATA_VIZ_MODE', raising=False)
    return storage.save(name, frame)['id']


def _spec(positive, features=('before', 'after')):
    return AnalysisConfig(method='mcnemar', features=list(features),
                          positive_category=category_token(positive), execution_mode='exact')


def _recommend_pair(identifier, spec):
    result = recommend(identifier, spec)
    selected = result['selected']
    assert len(selected) == 2
    ready = spec.model_copy(update={'features': selected})
    validated = check(identifier, ready)
    assert validated['valid'], validated
    return result, selected


def test_bool_pair_beats_higher_scored_numeric_decoys_and_true_token_is_typed(tmp_path, monkeypatch):
    n = 100
    after = np.where(np.arange(n) % 2, True, False).astype(object)
    after[::10] = None
    # `before` is constant on purpose; McNemar still has two combined states.
    frame = pd.DataFrame({'a': np.arange(n) % 2, 'b': (np.arange(n) // 2) % 2,
                          'before': np.ones(n, dtype=bool), 'after': after})
    identifier = _persist(tmp_path, monkeypatch, frame, 'boolean matched states')
    spec = _spec(True)
    recommendation, selected = _recommend_pair(identifier, spec)
    scores = {row['column']: row['score'] for row in recommendation['candidates']}
    assert scores['a'] > scores['before'] and scores['b'] > scores['after']
    assert selected == ['before', 'after']
    assert not check(identifier, spec.model_copy(update={'positive_category': category_token('True')}))['valid']
    assert category_token(True) != category_token(1) != category_token('1')


def test_text_yes_pair_beats_higher_scored_numeric_decoys(tmp_path, monkeypatch):
    n = 100
    before = np.where(np.arange(n) % 2, 'yes', 'no').astype(object)
    after = np.where(np.arange(n) % 3, 'yes', 'no').astype(object)
    before[::10] = None
    after[::10] = None
    frame = pd.DataFrame({'a': np.arange(n) % 2, 'b': (np.arange(n) // 2) % 2,
                          'before': before, 'after': after})
    identifier = _persist(tmp_path, monkeypatch, frame, 'text matched states')
    spec = _spec('yes')
    recommendation, selected = _recommend_pair(identifier, spec)
    scores = {row['column']: row['score'] for row in recommendation['candidates']}
    assert scores['a'] > scores['before'] and scores['b'] > scores['after']
    assert selected == ['before', 'after']


def test_legacy_numeric_pair_remains_recommended_and_string_one_is_not_numeric_one(tmp_path, monkeypatch):
    n = 100
    before = np.arange(n) % 2
    after = (np.arange(n) // 2) % 2
    a = (np.arange(n) % 2).astype(float)
    b = ((np.arange(n) // 2) % 2).astype(float)
    a[::10] = np.nan
    b[::10] = np.nan
    frame = pd.DataFrame({'a': a, 'b': b, 'before': before, 'after': after})
    identifier = _persist(tmp_path, monkeypatch, frame, 'numeric matched states')
    spec = _spec(1)
    recommendation, selected = _recommend_pair(identifier, spec)
    assert selected == ['before', 'after']
    assert not check(identifier, spec.model_copy(update={'positive_category': category_token('1')}))['valid']
    assert category_token(1) != category_token(True) and category_token(1) != category_token('1')


def test_mixed_typed_before_after_are_not_auto_paired(tmp_path, monkeypatch):
    n = 100
    before = np.arange(n) % 2
    after = np.where((np.arange(n) // 2) % 2, '1', '0').astype(object)
    a = (np.arange(n) % 2).astype(float)
    b = ((np.arange(n) // 2) % 2).astype(float)
    a[::10] = np.nan
    b[::10] = np.nan
    frame = pd.DataFrame({'a': a, 'b': b, 'before': before, 'after': after})
    identifier = _persist(tmp_path, monkeypatch, frame, 'mixed typed matched states')
    # The disjoint token types make the high-coverage pair ineligible as a matched coding.
    spec = _spec(1)
    recommendation, selected = _recommend_pair(identifier, spec)
    assert not (set(selected) == {'before', 'after'})
    assert recommendation['categorical_screening']['checked_columns'] >= 2
    columns = {item['column']: item for item in recommendation['candidates']}
    from app.engine import numeric
    assert all(numeric(columns[name]['dtype']) for name in selected)


def test_malformed_positive_token_returns_no_automatic_pair(tmp_path, monkeypatch):
    n = 20
    frame = pd.DataFrame({'before': np.arange(n) % 2, 'after': (np.arange(n) // 2) % 2})
    identifier = _persist(tmp_path, monkeypatch, frame, 'malformed positive token')
    spec = _spec(1).model_copy(update={'positive_category': '{}'})
    recommendation = recommend(identifier, spec)
    assert recommendation['selected'] == []
    assert any('selected typed positive state' in warning for warning in recommendation['warnings'])


def test_mcnemar_finds_shared_coding_after_higher_ranked_batches(tmp_path, monkeypatch):
    frame = pd.DataFrame({f'decoy_{index}': ['other_a', 'other_b'] * 40 for index in range(65)})
    frame['usable_a'] = [None] * 10 + ['yes', 'no'] * 35
    frame['usable_b'] = ['yes', 'no'] * 35 + [None] * 10
    identifier = _persist(tmp_path, monkeypatch, frame, 'wide matched states')

    result, selected = _recommend_pair(identifier, _spec('yes', features=()))
    assert selected == ['usable_a', 'usable_b']
    assert result['categorical_screening']['checked_columns'] == 67

