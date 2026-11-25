import math

import polars as pl

from app import execution, polars_engine, storage
from app.charts import ChartRequest
from app.features.visualization import point_preview_group as group


def _register(tmp_path, monkeypatch, frame):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'polars')
    monkeypatch.setenv('PRISM_POINT_CACHE_BYTES', '0')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'points.sqlite3')
    frame.write_parquet(tmp_path / 'points.parquet', row_group_size=100)
    return storage.register('points', {'kind': 'file', 'path': 'points.parquet'})['id']


def _chart(y, cap, **extra):
    return ChartRequest(kind='scatter', x='ordinal', y=y, max_points=cap, preview_only=True, **extra)


def _count_collect(monkeypatch):
    collect = polars_engine.collect
    reads = []

    def tracked(frame):
        result = collect(frame)
        reads.append(result.shape)
        return result

    monkeypatch.setattr(polars_engine, 'collect', tracked)
    return reads


def _stable(result):
    result = {key: value for key, value in result.items() if key != 'measurements'}
    result['basis'] = {key: value for key, value in result['basis'].items() if key != 'computed_at'}
    return result


def test_group_reads_bounded_union_and_keeps_independent_samples(tmp_path, monkeypatch):
    population = 30_000
    source = _register(tmp_path, monkeypatch, pl.DataFrame({
        'ordinal': range(population), 'a': range(population - 1, -1, -1),
        'b': range(population), 'irrelevant': ['pruned'] * population,
    }))
    specs = [_chart('a', 19), _chart('b', 23), _chart('ordinal', 19)]
    expected = [_stable(execution.chart(source, spec)) for spec in specs]
    reads = _count_collect(monkeypatch)

    results = group.prepare(source, specs)

    assert [_stable(execution.finish_chart(source, spec, result)) for spec, result in zip(specs, results)] == expected
    assert len(reads) == 1
    assert 23 <= reads[0][0] <= 42
    assert reads[0][1] == 4  # Ordinal, X, and two distinct Y columns.


def test_group_handles_sparse_points_and_falls_back_for_priority_samples(tmp_path, monkeypatch):
    source = _register(tmp_path, monkeypatch, pl.DataFrame({
        'ordinal': [4., 7., None, 1., math.nan, 3., 8.],
        'sparse': [1., math.inf, 2., None, 3., -4., 6.],
        'other': [4., 7., 2., 1., 5., 3., 8.],
    }))
    sparse = _chart('sparse', 3)
    other = _chart('other', 5)
    overflow = _chart('sparse', 2)
    filtered = _chart('other', 5, cross_filters=[{'column': 'other', 'operator': 'range', 'lower': 4}])
    expected = [_stable(execution.chart(source, spec)) for spec in (sparse, other)]
    reads = _count_collect(monkeypatch)

    a, b, c, d = group.prepare(source, [sparse, other, overflow, filtered])

    assert [_stable(execution.finish_chart(source, spec, result)) for spec, result in [(sparse, a), (other, b)]] == expected
    assert [point['x'] for point in a['data']] == [4, 3, 8]
    assert c is d is None
    assert reads == [(7, 4)]


def test_compact_results_reuse_cache_without_removing_interactive_selections(tmp_path, monkeypatch):
    source = _register(tmp_path, monkeypatch, pl.DataFrame({'ordinal': range(100), 'y': range(100)}))
    monkeypatch.setenv('PRISM_POINT_CACHE_BYTES', '100000')
    specs = [_chart('ordinal', 8), _chart('y', 12)]
    reads = _count_collect(monkeypatch)

    first = group.prepare(source, specs)
    lookups = []
    profile = storage.chart_profile
    definition = storage.definition

    def load_profile(identifier):
        lookups.append('profile')
        return profile(identifier)

    def load_definition(identifier):
        lookups.append('definition')
        return definition(identifier)

    monkeypatch.setattr(storage, 'chart_profile', load_profile)
    monkeypatch.setattr(storage, 'definition', load_definition)
    assert first == group.prepare(source, specs)
    assert lookups == ['profile', 'definition']
    assert execution.chart(source, specs[0])['data'] == first[0]['data']
    assert len(reads) == 1
    assert all('selections' not in result for result in first)
    interactive = execution.chart(source, specs[0].model_copy(update={'preview_only': False}))
    assert len(interactive['selections']) == 8
    assert len(reads) == 2
