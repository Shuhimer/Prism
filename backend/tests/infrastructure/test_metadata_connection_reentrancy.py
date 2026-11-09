"""Nested metadata access must not consume a second pool slot or cross owners."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import copy_context
from threading import Barrier,BoundedSemaphore,Lock
import pytest
from app.cluster import db

class Connection:
    def __init__(self):self.events=[];self.depth=0
    @contextmanager
    def transaction(self):
        self.depth+=1;self.events.append(('begin',self.depth))
        try:yield self
        except BaseException:
            self.events.append(('rollback',self.depth));raise
        else:self.events.append(('commit',self.depth))
        finally:self.depth-=1

class Pool:
    def __init__(self,size):self.slots=BoundedSemaphore(size);self.checkouts=0;self.lock=Lock()
    @contextmanager
    def connection(self):
        if not self.slots.acquire(timeout=.2):raise TimeoutError('Nested checkout exhausted the fixed metadata pool')
        with self.lock:self.checkouts+=1
        try:yield Connection()
        finally:self.slots.release()


def test_four_outer_requests_can_each_authorize_nested_access(monkeypatch):
    pool=Pool(4);monkeypatch.setattr(db,'pool',lambda:pool);barrier=Barrier(4)
    def request(_):
        with db.connection() as outer:
            barrier.wait(timeout=2)
            with db.connection() as nested:
                assert nested is outer
                assert outer.depth==2
            return outer
    with ThreadPoolExecutor(max_workers=4) as executor:connections=list(executor.map(request,range(4)))
    assert pool.checkouts==4
    assert len(set(map(id,connections)))==4


def test_nested_failure_rolls_back_savepoint_and_context_resets(monkeypatch):
    pool=Pool(1);monkeypatch.setattr(db,'pool',lambda:pool)
    with db.connection() as outer:
        with pytest.raises(ValueError):
            with db.connection() as inner:
                assert inner is outer
                raise ValueError('savepoint only')
        with db.connection() as inner:assert inner is outer
    assert outer.events==[('begin',1),('begin',2),('rollback',2),('begin',2),('commit',2),('commit',1)]
    with db.connection() as after:assert after is not outer
    assert db._active_connection.get() is None


def test_copied_context_does_not_share_connection_across_threads(monkeypatch):
    pool=Pool(2);monkeypatch.setattr(db,'pool',lambda:pool)
    with db.connection() as parent:
        copied=copy_context()
        def child():
            with db.connection() as connection:return connection
        with ThreadPoolExecutor(max_workers=1) as executor:
            other=executor.submit(copied.run,child).result(timeout=2)
        assert other is not parent
    assert pool.checkouts==2


def test_child_async_task_does_not_reuse_parent_connection(monkeypatch):
    pool=Pool(2);monkeypatch.setattr(db,'pool',lambda:pool)
    async def scenario():
        with db.connection() as parent:
            async def child():
                with db.connection() as connection:return connection
            other=await asyncio.create_task(child())
            assert other is not parent
            with db.connection() as nested:assert nested is parent
    asyncio.run(scenario())
    assert pool.checkouts==2


def test_outer_failure_does_not_leak_active_connection(monkeypatch):
    pool=Pool(1);monkeypatch.setattr(db,'pool',lambda:pool)
    with pytest.raises(RuntimeError):
        with db.connection():raise RuntimeError('outer rollback')
    assert db._active_connection.get() is None
    with db.connection() as fresh:assert fresh.depth==1


def test_captured_same_owner_context_cannot_revive_returned_connection(monkeypatch):
    pool=Pool(1);monkeypatch.setattr(db,'pool',lambda:pool)
    with db.connection() as old:
        captured=copy_context()
    def later():
        with db.connection() as connection:return connection
    fresh=captured.run(later)
    assert fresh is not old and pool.checkouts==2
    assert not captured.get(db._active_connection).active
