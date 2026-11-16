"""Regression coverage for reusing persisted marginal counts when roles are complete."""

import numpy as np
import pandas as pd
import pytest

from app import engine, execution, storage
from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import rank, recommend


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')


def _forbid_source_reads(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Complete role metadata should avoid a source scan')

    monkeypatch.setattr(engine, 'session', forbidden)
    monkeypatch.setattr(execution, 'profile', forbidden)


def test_wide_complete_numeric_target_reuses_persisted_counts(monkeypatch):
    rows = 300
    frame = pd.DataFrame({f'feature_{i:03d}': np.arange(rows, dtype=float) + i
                          for i in range(300)})
    frame['target'] = np.linspace(0.0, 1.0, rows)
    frame['sparse_feature'] = np.r_[np.full(7, np.nan), np.arange(rows - 7, dtype=float)]
    frame['infinite_feature'] = np.arange(rows, dtype=float)
    frame.loc[:4, 'infinite_feature'] = np.inf
    dataset = storage.save('wide complete target', frame)
    from app.features.datasets.statistics import candidate_stats, ensure
    profile = ensure(dataset['id'])
    expected = rank(profile['columns'], candidate_stats(profile), rows,
                    AnalysisConfig(method='ridge', target='target'))
    _forbid_source_reads(monkeypatch)

    result = recommend(dataset['id'], AnalysisConfig(method='ridge', target='target'))

    by_name = {candidate['column']: candidate for candidate in result['candidates']}
    assert len(by_name) == 303
    assert all(by_name[f'feature_{i:03d}']['count'] == rows and
               by_name[f'feature_{i:03d}']['joint_count'] == rows for i in range(300))
    assert by_name['sparse_feature']['count'] == by_name['sparse_feature']['joint_count'] == rows - 7
    assert by_name['infinite_feature']['count'] == by_name['infinite_feature']['joint_count'] == rows - 5
    assert by_name['target']['count'] == by_name['target']['joint_count'] == rows
    # A full valid role set leaves marginal rank inputs and ranking unchanged.
    assert result['selected'] == expected['selected']
    assert {name: item['score'] for name, item in by_name.items()} == {
        item['column']: item['score'] for item in expected['candidates']
    }


@pytest.mark.parametrize('role_case', ['categorical_group', 'timestamp_order'])
def test_complete_nonnumeric_group_or_order_reuses_counts(monkeypatch, role_case):
    rows = 80
    frame = pd.DataFrame({'measure': np.linspace(1, 10, rows)})
    if role_case == 'categorical_group':
        frame['group'] = np.where(np.arange(rows) % 2, 'control', 'treated')
        spec = AnalysisConfig(method='welch_anova', group='group')
    else:
        frame['time'] = pd.date_range('2026-01-01', periods=rows, freq='h')
        spec = AnalysisConfig(method='seasonal_decompose', order_column='time')
    dataset = storage.save(f'complete {role_case}', frame)
    _forbid_source_reads(monkeypatch)

    result = recommend(dataset['id'], spec)

    measured = next(item for item in result['candidates'] if item['column'] == 'measure')
    role = 'group' if role_case == 'categorical_group' else 'time'
    assert measured['count'] == measured['joint_count'] == rows
    assert next(item for item in result['candidates'] if item['column'] == role)['count'] == rows


@pytest.mark.parametrize('invalid_target', ['null', 'infinity'])
def test_incomplete_numeric_target_keeps_exact_joint_scan(invalid_target):
    target = np.arange(12, dtype=float)
    target[0] = np.nan if invalid_target == 'null' else np.inf
    frame = pd.DataFrame({'target': target, 'feature': np.arange(12, dtype=float)})
    dataset = storage.save(f'target with {invalid_target}', frame)

    result = recommend(dataset['id'], AnalysisConfig(method='ridge', target='target'))

    by_name = {candidate['column']: candidate for candidate in result['candidates']}
    assert by_name['target']['count'] == 11
    assert by_name['feature']['count'] == 12
    assert by_name['feature']['joint_count'] == 11


def test_missing_role_count_metadata_falls_back_to_joint_scan(monkeypatch):
    from app import engine
    from app.features.datasets import statistics

    rows = 12
    dataset = storage.save('incomplete role metadata', pd.DataFrame({
        'target': np.arange(rows, dtype=float),
        'feature': np.arange(rows, dtype=float),
    }))
    original = statistics.candidate_stats

    def incomplete(profile):
        result = original(profile)
        result['target'].pop('count')
        return result

    monkeypatch.setattr(statistics, 'candidate_stats', incomplete)
    original_rows = engine.rows
    scan_queries = []

    def counted_rows(connection, query, **kwargs):
        scan_queries.append(query)
        return original_rows(connection, query, **kwargs)

    monkeypatch.setattr(engine, 'rows', counted_rows)
    result = recommend(dataset['id'], AnalysisConfig(method='ridge', target='target'))

    by_name = {candidate['column']: candidate for candidate in result['candidates']}
    assert by_name['feature']['joint_count'] == rows
    assert len(scan_queries) == 1
