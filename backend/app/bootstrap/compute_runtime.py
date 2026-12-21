"""Size query engines before importing native libraries or starting a Celery pool."""

import os
import sys
from pathlib import Path


def _read_limit(filename):
    try:
        return Path("/sys/fs/cgroup", filename).read_text().strip()
    except OSError:
        return ""


def available_resources():
    try:
        cores = len(os.sched_getaffinity(0))
    except AttributeError:
        cores = os.cpu_count() or 1
    quota = _read_limit("cpu.max").split()
    if not quota:
        quota = [
            _read_limit("cpu/cpu.cfs_quota_us"),
            _read_limit("cpu/cpu.cfs_period_us"),
        ]
    if (
        len(quota) == 2
        and all(value.isdigit() for value in quota)
        and int(quota[1]) > 0
    ):
        cores = min(cores, max(1, int(quota[0]) // int(quota[1])))
    memory = _read_limit("memory.max") or _read_limit("memory/memory.limit_in_bytes")
    try:
        physical_mib = (
            os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // (1024 * 1024)
        )
    except (AttributeError, OSError, ValueError):
        physical_mib = 4096
    memory_mib = (
        min(physical_mib, int(memory) // (1024 * 1024))
        if memory.isdigit()
        else physical_mib
    )
    # Downward API values refer to this container, also on cgroup v1 nodes.
    if "PRISM_CPU_MILLIS" in os.environ:
        cores = min(cores, max(1, int(os.environ["PRISM_CPU_MILLIS"]) // 1000))
    if "PRISM_MEMORY_MIB" in os.environ:
        memory_mib = min(memory_mib, int(os.environ["PRISM_MEMORY_MIB"]))
    return max(1, cores), max(1, memory_mib)


def pool_budget(cores, memory_mib, max_processes, memory_per_process):
    if min(cores, memory_mib, max_processes, memory_per_process) < 1:
        raise ValueError("Worker resource settings must be positive integers")
    # Leave room for the supervisor, shared cache, and interpreter overhead.
    reserve = min(memory_mib // 2, max(512, memory_mib // 8))
    usable = memory_mib - reserve
    processes = min(max_processes, cores, max(1, usable // memory_per_process))
    per_child = usable // processes
    threads = min(max(1, cores // processes), max(1, per_child // 512))
    return processes, threads, per_child


def main(args):
    role, *options = args
    cores, memory = available_resources()
    worker = role == "worker"
    if role not in {"worker", "api"}:
        raise ValueError("Expected api or worker")
    processes, threads, per_child = pool_budget(
        cores,
        memory,
        int(os.getenv("PRISM_WORKER_MAX_PROCESSES", "4")) if worker else 1,
        int(os.getenv("PRISM_WORKER_PROCESS_MEMORY_MIB", "3072")) if worker else 1,
    )
    # Local API also runs two background jobs and serves foreground queries.
    if not worker:
        threads = min(8, max(1, (threads + 1) // 2))
    env = os.environ.copy()
    for name in ("POLARS_MAX_THREADS", "DATA_VIZ_QUERY_THREADS"):
        env[name] = str(min(threads, max(1, int(env.get(name, threads)))))
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        env[name] = str(min(threads, max(1, int(env.get(name, "1")))))
    if worker:
        # RSS recycling takes effect after a task, allowing allocator arenas to be reclaimed.
        command = [
            "celery",
            "-A",
            "app.cluster.queue:app",
            "worker",
            "--pool=prefork",
            f"--concurrency={processes}",
            f"--max-memory-per-child={per_child * 1024}",
            *options,
        ]
    else:
        command = [sys.executable, "-m", "uvicorn", "app.main:app", *options]
    print(
        f"Prism {role}: processes={processes}, Polars threads={env['POLARS_MAX_THREADS']}, "
        f"DuckDB requested threads={env['DATA_VIZ_QUERY_THREADS']}",
        flush=True,
    )
    os.execvpe(command[0], command, env)


if __name__ == "__main__":
    main(sys.argv[1:])
