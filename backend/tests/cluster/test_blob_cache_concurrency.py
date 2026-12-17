"""Filesystem concurrency tests with deterministic, paused object transfers."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
import hashlib
import pytest
from fastapi import HTTPException
from app.cluster import blobs


@pytest.fixture
def transfers(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('PRISM_S3_BUCKET', 'test')
    monkeypatch.setenv('PRISM_CACHE_BYTES', '100')
    started, release = Event(), Event()
    calls = []
    lock = Lock()

    class Body:
        def __init__(self, slow): self.slow = slow
        def iter_chunks(self, _):
            if self.slow:
                started.set()
                assert release.wait(5), 'test did not release download'
            yield b'1234567890'
        def close(self): pass

    class Client:
        def get_object(self, **kwargs):
            with lock: calls.append(kwargs['Key'])
            return {'Body': Body('slow' in kwargs['Key'])}

    monkeypatch.setattr(blobs, 'client', lambda: Client())
    def item(name):
        return {'key': blobs.prefix() + name + '.parquet', 'size': 10, 'etag': name}
    def read(value):
        with blobs.cache_scope(): return blobs.local(value).read_bytes()
    yield item, read, started, release, calls, tmp_path
    release.set()


def test_slow_download_does_not_block_other_download_or_warm_hit(transfers):
    item, read, started, release, calls, _ = transfers
    warm = item('warm')
    assert read(warm) == b'1234567890'
    with ThreadPoolExecutor(3) as pool:
        slow = pool.submit(read, item('slow'))
        try:
            assert started.wait(2)
            assert pool.submit(read, warm).result(timeout=2) == b'1234567890'
            assert pool.submit(read, item('cold')).result(timeout=2) == b'1234567890'
        finally: release.set()
        assert slow.result(timeout=2) == b'1234567890'
    assert calls.count(warm['key']) == 1


def test_same_object_download_is_coalesced(transfers):
    item, read, started, release, calls, _ = transfers
    value = item('slow')
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(read, value)
        try:
            assert started.wait(2)
            second = pool.submit(read, value)
        finally: release.set()
        assert first.result(timeout=2) == second.result(timeout=2) == b'1234567890'
    assert calls == [value['key']]


def test_active_download_reserves_capacity(transfers, monkeypatch):
    item, read, started, release, calls, root = transfers
    monkeypatch.setenv('PRISM_CACHE_BYTES', '15')
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(read, item('slow'))
        try:
            assert started.wait(2)
            with pytest.raises(HTTPException) as error:
                pool.submit(read, item('other')).result(timeout=2)
            assert error.value.status_code == 507
        finally: release.set()
        first.result(timeout=2)
    assert not list((root/'cache').glob('*.reserve'))


def test_abandoned_reservation_reclaimed(transfers, monkeypatch):
    item, read, _, _, _, root = transfers
    monkeypatch.setenv('PRISM_CACHE_BYTES', '10')
    cache = root/'cache'; cache.mkdir()
    (cache/'abandoned.parquet.reserve').write_text('10')
    (cache/'abandoned.parquet.partial').write_bytes(b'123')
    assert read(item('other')) == b'1234567890'
    assert not list(cache.glob('*.reserve'))
    assert not list(cache.glob('*.partial'))


def test_failed_download_releases_reservation(transfers):
    item, read, _, _, _, root = transfers
    value = item('other'); value['sha256'] = hashlib.sha256(b'wrong').hexdigest()
    with pytest.raises(HTTPException) as error: read(value)
    assert error.value.status_code == 409
    assert not list((root/'cache').glob('*.reserve'))
    assert not list((root/'cache').glob('*.partial'))
    assert not list((root/'cache').glob('*.parquet'))


def test_read_pin_prevents_eviction(transfers, monkeypatch):
    item, read, _, _, _, _ = transfers
    monkeypatch.setenv('PRISM_CACHE_BYTES', '15')
    with blobs.cache_scope():
        pinned = blobs.local(item('first'))
        with pytest.raises(HTTPException) as error: read(item('second'))
        assert error.value.status_code == 507
        assert pinned.read_bytes() == b'1234567890'
    assert read(item('second')) == b'1234567890'


def test_get_failure_releases_reservation(transfers, monkeypatch):
    item, read, _, _, _, root = transfers
    class BrokenClient:
        def get_object(self, **kwargs): raise OSError('object store unavailable')
    monkeypatch.setattr(blobs, 'client', lambda: BrokenClient())
    with pytest.raises(OSError): read(item('other'))
    assert not list((root/'cache').glob('*.reserve'))
    assert not list((root/'cache').glob('*.partial'))


def test_process_lock_timeout_and_recovery_after_termination(transfers, monkeypatch):
    import multiprocessing

    item, read, _, _, _, root = transfers
    monkeypatch.setenv('PRISM_CACHE_BYTES', '10')
    ctx = multiprocessing.get_context('fork')
    started, release = ctx.Event(), ctx.Event()

    class Body:
        def iter_chunks(self, _):
            started.set()
            release.wait(30)
            yield b'1234567890'
        def close(self): pass

    class Client:
        def get_object(self, **kwargs): return {'Body': Body()}

    monkeypatch.setattr(blobs, 'client', lambda: Client())
    worker = ctx.Process(target=read, args=(item('slow'),))
    worker.start()
    try:
        assert started.wait(5)
        with pytest.raises(HTTPException) as error:
            read(item('other'))
        assert error.value.status_code == 507
        assert list((root/'cache').glob('*.reserve'))
    finally:
        worker.terminate()
        worker.join(5)
        assert not worker.is_alive()
    class FastBody:
        def iter_chunks(self, _): yield b'1234567890'
        def close(self): pass
    class FastClient:
        def get_object(self, **kwargs): return {'Body': FastBody()}
    monkeypatch.setattr(blobs, 'client', lambda: FastClient())
    assert read(item('other')) == b'1234567890'
    assert not list((root/'cache').glob('*.reserve'))
    assert not list((root/'cache').glob('*.partial'))
