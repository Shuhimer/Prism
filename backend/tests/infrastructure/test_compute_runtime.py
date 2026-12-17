import pytest

from app.bootstrap import compute_runtime as runtime


def test_worker_sizing_respects_cpu_and_memory():
    assert runtime.pool_budget(2, 4096, 4, 3072)[:2] == (1, 2)
    assert runtime.pool_budget(8, 16384, 4, 3072)[:2] == (4, 2)
    assert runtime.pool_budget(16, 4096, 4, 3072)[:2] == (1, 7)
    assert runtime.pool_budget(1, 512, 4, 3072)[:2] == (1, 1)


def test_launcher_sets_native_pool_before_exec(monkeypatch):
    monkeypatch.setattr(runtime, 'available_resources', lambda: (8, 16384))
    for name in ('POLARS_MAX_THREADS','PRISM_WORKER_MAX_PROCESSES','PRISM_WORKER_PROCESS_MEMORY_MIB'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('DATA_VIZ_QUERY_THREADS', '1')
    calls = []
    monkeypatch.setattr(runtime.os, 'execvpe', lambda name, argv, env: calls.append((argv, env)))
    runtime.main(['worker', '--queues', 'prism.batch'])
    command, env = calls.pop()
    assert '--pool=prefork' in command and '--concurrency=4' in command
    assert command[-2:] == ['--queues', 'prism.batch']
    assert env['POLARS_MAX_THREADS'] == '2' and env['DATA_VIZ_QUERY_THREADS'] == '1'
    runtime.main(['api', '--port', '8000'])
    command, env = calls.pop()
    assert command[-5:] == ['-m','uvicorn','app.main:app','--port','8000']
    assert env['POLARS_MAX_THREADS'] == '4'


@pytest.mark.parametrize('limits', [
    {'cpu.max':'250000 100000', 'memory.max':str(3 * 1024**3)},
    {'cpu/cpu.cfs_quota_us':'250000', 'cpu/cpu.cfs_period_us':'100000',
     'memory/memory.limit_in_bytes':str(3 * 1024**3)},
])
def test_container_limits_override_host_size(monkeypatch, limits):
    monkeypatch.setattr(runtime, '_read_limit', lambda name: limits.get(name, ''))
    monkeypatch.setattr(runtime.os, 'sched_getaffinity', lambda _: set(range(8)), raising=False)
    monkeypatch.setattr(runtime.os, 'sysconf', lambda name: 4096 if name == 'SC_PAGE_SIZE' else 2**22)
    monkeypatch.delenv('PRISM_CPU_MILLIS', raising=False)
    monkeypatch.delenv('PRISM_MEMORY_MIB', raising=False)
    assert runtime.available_resources() == (2, 3072)
    monkeypatch.setenv('PRISM_CPU_MILLIS', '500')
    monkeypatch.setenv('PRISM_MEMORY_MIB', '1024')
    assert runtime.available_resources() == (1, 1024)


def test_recycling_keeps_a_memory_guard_and_allows_rollback(monkeypatch):
    from app.cluster.queue import recycling_limits

    monkeypatch.delenv('PRISM_WORKER_MAX_TASKS_PER_CHILD', raising=False)
    monkeypatch.setenv('PRISM_WORKER_PROCESS_MEMORY_MIB', '1024')
    assert recycling_limits() == {'worker_max_tasks_per_child': 100, 'worker_max_memory_per_child': 1048576}
    monkeypatch.setenv('PRISM_WORKER_MAX_TASKS_PER_CHILD', '20')
    assert recycling_limits()['worker_max_tasks_per_child'] == 20
    for value in ('0', '-1', '10001', 'bad'):
        monkeypatch.setenv('PRISM_WORKER_MAX_TASKS_PER_CHILD', value)
        with pytest.raises(ValueError):
            recycling_limits()
