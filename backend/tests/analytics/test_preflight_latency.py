"""Preflight avoids unnecessary source construction and coalesces repeat scans."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, Lock
import time

import pandas as pd
import pytest

from app import engine, storage
from app.analysis import AnalysisConfig
from app.cluster.context import scope
from app.features.analytics import preflight
from app.features.analytics.preflight import check


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    with preflight._cache_lock:
        preflight._cache.clear()
        preflight._inflight.clear()
    yield
    with preflight._cache_lock:
        preflight._cache.clear()
        assert not preflight._inflight


def test_schema_only_descriptive_and_invalid_ridge_do_not_build_source(monkeypatch):
    dataset = storage.save('schema only', pd.DataFrame({'x': range(30), 'y': range(30)}))

    def forbidden(*args, **kwargs):
        pytest.fail('This preflight should not construct a source query')

    monkeypatch.setattr(engine, 'source', forbidden)
    descriptive = check(dataset['id'], AnalysisConfig(method='descriptive', features=['x']))
    invalid = check(dataset['id'], AnalysisConfig(method='ridge', features=['x', 'y'], target='y'))

    assert descriptive['valid']
    assert not invalid['valid']
    assert any('Target must not also be a predictor' in error for error in invalid['errors'])


def test_valid_exact_ridge_preflight_builds_source_once(monkeypatch):
    dataset = storage.save('valid ridge', pd.DataFrame({'x': range(30), 'target': range(30)}))
    original = engine.source
    calls = []

    def counted(identifier):
        calls.append(identifier)
        return original(identifier)

    monkeypatch.setattr(engine, 'source', counted)
    result = check(dataset['id'], AnalysisConfig(
        method='ridge', features=['x'], target='target', execution_mode='exact'))

    assert result['valid'], result['errors']
    assert calls == [dataset['id']]


def test_concurrent_same_key_scans_are_coalesced(monkeypatch):
    calls = []
    call_lock = Lock()
    barrier = Barrier(8)
    sentinel = [{'n': 23}]

    def fake_rows(connection, query):
        with call_lock:
            calls.append(query)
        time.sleep(0.03)
        return sentinel

    monkeypatch.setattr(engine, 'rows', fake_rows)

    def scan_together(_):
        barrier.wait()
        return preflight.scan(object(), 'SELECT 23 AS n /* same cold query */')

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(scan_together, range(8)))

    assert calls == ['SELECT 23 AS n /* same cold query */']
    assert all(result is sentinel for result in results)
    with preflight._cache_lock:
        assert preflight._inflight == {}


def test_distinct_queries_do_not_coalesce_on_hash_collision(monkeypatch):
    both_entered = Event()
    release = Event()
    calls = []
    call_lock = Lock()

    def fake_rows(connection, query):
        with call_lock:
            calls.append(query)
            if len(calls) == 2:
                both_entered.set()
        assert release.wait(timeout=2), 'Both distinct scans should be allowed to run concurrently'
        return [{'query': query}]

    monkeypatch.setattr(engine, 'rows', fake_rows)
    # The old striped-lock implementation serialized all keys in this stripe.
    monkeypatch.setattr(preflight, 'hash', lambda _key: 0, raising=False)
    queries = ['SELECT 1 /* collision one */', 'SELECT 2 /* collision two */']
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(preflight.scan, object(), query) for query in queries]
        try:
            overlapped = both_entered.wait(timeout=2)
        finally:
            release.set()
        results = [future.result(timeout=3) for future in futures]

    assert overlapped, f'Distinct source scans did not overlap: {calls!r}'
    assert sorted(calls) == sorted(queries)
    assert {result[0]['query'] for result in results} == set(queries)
    with preflight._cache_lock:
        assert preflight._inflight == {}


def test_scan_cache_is_principal_scoped_and_exceptions_are_not_cached(monkeypatch):
    calls = []

    def fake_rows(connection, query):
        calls.append(query)
        if len(calls) == 1:
            raise RuntimeError('transient scan error')
        return [{'n': len(calls)}]

    monkeypatch.setattr(engine, 'rows', fake_rows)
    query = 'SELECT 1 AS n /* identity and retry */'
    with scope('alice', 'workspace-a'):
        with pytest.raises(RuntimeError, match='transient'):
            preflight.scan(object(), query)
        first = preflight.scan(object(), query)
        assert preflight.scan(object(), query) is first
    with scope('bob', 'workspace-a'):
        other_principal = preflight.scan(object(), query)

    assert first != other_principal
    assert len(calls) == 3
    with preflight._cache_lock:
        assert preflight._inflight == {}


def test_flight_registry_overflow_skips_unknown_key_but_joins_existing(monkeypatch):
    monkeypatch.setattr(preflight, '_MAX_INFLIGHT', 1)
    a_entered = Event()
    release_a = Event()
    b_entered = Event()
    calls = []
    call_lock = Lock()
    sentinel_a = [{'n': 'a'}]
    sentinel_b = [{'n': 'b'}]

    def fake_rows(connection, query):
        with call_lock:
            calls.append(query)
        if 'flight-a' in query:
            a_entered.set()
            assert release_a.wait(timeout=2), 'Owner for A was not released'
            return sentinel_a
        b_entered.set()
        return sentinel_b

    monkeypatch.setattr(engine, 'rows', fake_rows)
    query_a = 'SELECT 1 /* flight-a */'
    query_b = 'SELECT 2 /* overflow-b */'
    with ThreadPoolExecutor(max_workers=3) as pool:
        owner_a = pool.submit(preflight.scan, object(), query_a)
        assert a_entered.wait(timeout=2)

        follower_a = pool.submit(preflight.scan, object(), query_a)
        # Wait until the follower has acquired its registry lease before trying B.
        deadline = time.monotonic() + 2
        while True:
            with preflight._cache_lock:
                flight = next(iter(preflight._inflight.values()), None)
                users = flight['users'] if flight else 0
            if users >= 2:
                break
            assert time.monotonic() < deadline, 'Same-key follower did not join the flight'
            time.sleep(0.005)

        overflow_b = pool.submit(preflight.scan, object(), query_b)
        assert b_entered.wait(timeout=2), 'Unknown overflow key waited for an unrelated flight'
        with preflight._cache_lock:
            assert len(preflight._inflight) <= 1
            assert query_a in next(iter(preflight._inflight))[-1]
        assert overflow_b.result(timeout=2) is sentinel_b

        release_a.set()
        assert owner_a.result(timeout=2) is sentinel_a
        assert follower_a.result(timeout=2) is sentinel_a

    assert calls.count(query_a) == 1
    assert calls.count(query_b) == 1
    with preflight._cache_lock:
        assert preflight._inflight == {}


def test_scan_cache_ttl_expiry(monkeypatch):
    now = [100.0]
    calls = []
    monkeypatch.setattr(preflight.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(engine, 'rows', lambda connection, query: calls.append(query) or [{'n': len(calls)}])
    query = 'SELECT 2 AS n /* expiry */'

    first = preflight.scan(object(), query)
    now[0] += 29.9
    assert preflight.scan(object(), query) is first
    now[0] += 0.2
    expired = preflight.scan(object(), query)

    assert expired != first
    assert len(calls) == 2
