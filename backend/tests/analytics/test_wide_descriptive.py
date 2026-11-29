import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app import engine, sql_analysis, storage
from app.analysis import AnalysisConfig
from app.query_models import CrossFilter


def test_descriptive_batches_preserve_schema_order_and_independent_valid_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    names = [f'column_{index}' for index in range(515)]
    frame = pd.DataFrame(np.arange(5)[:, None] + np.arange(len(names)), columns=names)
    frame.insert(2, 'quoted "category"', ['z', None, 'a', 'z', 'b'])
    frame.insert(3, 'partly finite', [np.inf, -np.inf, np.nan, 3.0, 5.0])
    frame.insert(4, 'all missing', np.nan)
    dataset = storage.save('wide descriptive data', frame)
    selected = list(frame.columns)
    config = AnalysisConfig(method='descriptive', features=selected[::-1])
    result = sql_analysis.run(dataset['id'], config)
    rows = result['tables'][0]['rows']
    assert [row['column'] for row in rows] == result['parameters']['features'] == selected
    assert rows[-1]['mean'] == 516
    assert not result['approximate_unique'] and not result['approximate_quantiles']

    comparison = config.model_copy(update={'features': selected[:6]})
    scalar = sql_analysis.run(dataset['id'], comparison)['tables'][0]['rows']
    assert rows[:6] == scalar
    assert rows[2]['count'] == 4 and rows[2]['min'] == 'a' and rows[2]['max'] == 'z'
    assert rows[2]['25%'] is None
    assert rows[3]['count'] == 2 and rows[3]['missing'] == 3
    assert rows[3]['25%'] == pytest.approx(3.5)
    assert rows[4]['count'] == 0 and rows[4]['missing'] == 5

    filtered = sql_analysis.run(dataset['id'], config, [CrossFilter(column=names[0], operator='range', lower=100)])
    assert filtered['source_rows'] == 0
    assert [row['column'] for row in filtered['tables'][0]['rows']] == selected
    assert all(row['count'] == row['unique'] == row['missing'] == 0 for row in filtered['tables'][0]['rows'])

    latest = config.model_copy(update={'execution_mode': 'latest'})
    with pytest.raises(HTTPException, match='only for ordered'):
        sql_analysis.run(dataset['id'], latest)


def test_wide_descriptive_sample_applies_one_known_cohort_to_all_batches(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    names = [f'c{index}' for index in range(515)]
    offsets = np.arange(len(names))
    frame = pd.DataFrame(np.arange(10)[:, None] + offsets, columns=names)
    path = tmp_path / 'wide.parquet'
    frame.to_parquet(path, index=False, row_group_size=3)
    dataset = storage.register('wide sampled data', {'kind': 'file', 'path': path.name})
    filtered = [CrossFilter(column='c0', operator='range', lower=3)]
    for requested, used in [(5, 5), (10, 7)]:
        config = AnalysisConfig(method='descriptive', features=names[::-1], execution_mode='sample', sample_size=requested)
        result = sql_analysis.run(dataset['id'], config, filtered)
        rows = result['tables'][0]['rows']
        assert result['sample_rows'] == result['used_rows'] == used
        assert result['population_rows'] == 7
        assert result['automatic_selection']['seed'] == 42
        assert [row['column'] for row in rows] == names
        assert all(row['count'] == used for row in rows)
        assert 3 <= rows[0]['min'] <= rows[0]['max'] <= 9
        for row, offset in zip(rows, offsets):
            assert row['mean'] - offset == pytest.approx(rows[0]['mean'])
            assert row['min'] - offset == rows[0]['min']
            assert row['max'] - offset == rows[0]['max']

    virtual = sql_analysis._run(dataset['id'], config.model_copy(update={'sample_size': 5}),
                               filters=filtered, source_override=engine.source(dataset['id']))
    assert virtual['sample_rows'] == 5
    assert [row['column'] for row in virtual['tables'][0]['rows']] == names
