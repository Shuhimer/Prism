from contextlib import contextmanager

import pytest

from app.cluster import dispatcher


@pytest.mark.parametrize('broker_fails',[False,True])
def test_publish_releases_all_database_transactions(monkeypatch,broker_fails):
    active=[];statements=[];released=[]
    class Connection:
        def execute(self,sql,args=()):
            assert active
            statements.append(sql)
    @contextmanager
    def connection():
        active.append(True)
        try:yield Connection()
        finally:active.pop()
    pending=[{'kind':'query','lane':'interactive','job_id':'job','outbox_id':1,'queue':'prism.interactive'}]
    def allocate(conn,limit):
        assert active and limit==1
        return [pending.pop()] if pending else []
    def publish(*args,**kwargs):
        assert not active, 'Broker I/O must not retain allocation locks or a database connection'
        if broker_fails:raise OSError('broker unavailable')
    monkeypatch.setattr(dispatcher.db,'connection',connection)
    monkeypatch.setattr(dispatcher.scheduling,'dispatch_rows',allocate)
    monkeypatch.setattr(dispatcher.scheduling,'release',lambda conn,identifier:released.append(identifier))
    monkeypatch.setattr(dispatcher.app,'send_task',publish)
    assert dispatcher.dispatch_once()==1
    assert released==(['job'] if broker_fails else [])
    assert any(('attempts=attempts+1' if broker_fails else 'delivered_at=now()') in sql for sql in statements)


def test_recovery_and_retention_failures_do_not_block_other_phases(monkeypatch):
    from app import activity,report_delivery,agent_runs
    calls=[]
    def fail():raise RuntimeError('source unavailable')
    monkeypatch.setattr(dispatcher.repository,'recover_expired',fail)
    monkeypatch.setattr(dispatcher,'dispatch_once',lambda:calls.append('dispatch'))
    monkeypatch.setattr(activity,'tick',fail)
    monkeypatch.setattr(report_delivery,'tick',lambda:calls.append('reports'))
    monkeypatch.setattr(agent_runs,'tick',lambda:calls.append('agent-runs'))
    dispatcher.run_iteration(retention=True)
    dispatcher.run_iteration(retention=True)
    assert calls==['dispatch','agent-runs','reports','dispatch','agent-runs','reports']


def test_slow_source_scheduler_does_not_block_dispatch(monkeypatch):
    import threading
    from app import managed_sources,agent_runs
    entered=threading.Event();release=threading.Event();stop=threading.Event();published=[]
    def slow_tick():
        entered.set()
        assert release.wait(5)
    monkeypatch.setattr(managed_sources,'tick',slow_tick)
    monkeypatch.setattr(dispatcher.repository,'recover_expired',lambda:None)
    monkeypatch.setattr(dispatcher,'dispatch_once',lambda:published.append('job'))
    monkeypatch.setattr(agent_runs,'tick',lambda:None)
    worker=threading.Thread(target=dispatcher.source_scheduler,args=(stop,))
    worker.start()
    try:
        assert entered.wait(2)
        dispatcher.run_iteration()
        dispatcher.run_iteration()
        assert published==['job','job']
    finally:
        stop.set();release.set();worker.join(timeout=2)
    assert not worker.is_alive()
