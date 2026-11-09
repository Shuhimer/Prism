"""Registration preserves usable finite columns even when native moments overflow."""
import json
import pandas as pd
import pytest
from app import storage


@pytest.fixture(autouse=True, params=['duckdb', 'polars'])
def isolated_profile(tmp_path, monkeypatch, request):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', request.param)
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'profiles.sqlite')


@pytest.mark.parametrize('values,mean,median', [
    ([-1.7e308, 1.7e308, -1.6e308, 1.6e308], 0, 0),
    ([1e308, 1, -1e308], 1 / 3, 1),
    ([1.7e308] * 4, 1.7e308, 1.7e308),
    ([5e-324, 1e-323, 1.5e-323], 1e-323, 1e-323),
])
def test_actual_registration_and_cached_profile(values, mean, median):
    item = storage.save('Finite numeric edge', pd.DataFrame({'x': values, 'group': ['A'] * len(values)}))
    assert item['columns'][0]['numeric'] is True
    summary = item['summary'][0]
    assert summary['count'] == len(values)
    assert summary['mean'] == pytest.approx(mean)
    assert summary['median'] == pytest.approx(median)
    if values[0] == -1.7e308:
        assert summary['std'] is None and summary['std_status'] == 'overflow'
    if values[0] == 5e-324:
        assert summary['std'] == 5e-324 and summary['mean'] == 1e-323
    assert storage.get(item['id'])['summary'] == item['summary']
    json.dumps(item, allow_nan=False)


def test_ordinary_profile_does_not_enter_recovery(monkeypatch):
    from app.features.datasets import profile_numeric
    monkeypatch.setattr(profile_numeric, 'recover_chunk', lambda *args: pytest.fail('ordinary profile must keep its existing fast path'))
    result = storage.save('Ordinary', pd.DataFrame({'x': [1., 2., 4., None], 'g': ['a', 'b', None, 'a']}))
    summary = result['summary'][0]
    assert summary['count'] == 3 and summary['mean'] == pytest.approx(7 / 3)
    assert summary['std'] == pytest.approx(pd.Series([1., 2., 4.]).std())


def test_agent_filtered_metadata_retains_numeric_overflow_reason():
    from app import agent
    item = storage.save('Extreme metadata', pd.DataFrame({
        'x': [-1.7e308, 1.7e308, -1.6e308, 1.6e308], 'g': ['A', 'A', 'B', 'B']}))
    result = agent.metadata(item['id'], {'columns': ['x'], 'filters': [
        {'column': 'g', 'operator': 'in', 'values': ['A']}]})
    column = result['columns'][0]
    assert column['numeric'] and column['count'] == 2 and column['mean'] == 0
    assert column['std'] is None and column['std_status'] == 'overflow'
    assert column['median'] == 0


def test_legacy_invalid_numeric_statistics_recover_once(monkeypatch):
    from app import execution
    from app.features.datasets import statistics
    item = storage.save('Legacy numeric profile', pd.DataFrame({'x': [1e308, 1., -1e308]}))
    legacy = storage.get(item['id'])
    for key in list(legacy['summary'][0]):
        if key.endswith(('_status', '_text')) or key == 'statistics_recovery':
            legacy['summary'][0].pop(key)
    legacy['summary'][0]['mean'] = None
    legacy['summary'][0]['std'] = None
    with storage.connect() as connection:
        connection.execute('UPDATE datasets SET profile_json=? WHERE id=?', (json.dumps(legacy), item['id']))
    original = execution.profile
    calls = []
    def counted(identifier):
        calls.append(identifier)
        return original(identifier)
    monkeypatch.setattr(execution, 'profile', counted)
    first = statistics.ensure(item['id'])
    second = statistics.ensure(item['id'])
    assert len(calls) == 1
    assert first['summary'] == second['summary']
    assert first['summary'][0]['mean'] == pytest.approx(1 / 3)
