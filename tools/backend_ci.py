"""Bound backend CI tests and keep only test identities, timings and stack frames."""

import faulthandler
import json
import os
from pathlib import Path
import re
import subprocess
import sysconfig
import tempfile
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
STDLIB = Path(sysconfig.get_path("stdlib"))
DETAIL_LIMIT = 10
STACK_LIMIT = 100
FRAME = re.compile(r'  File "([^"\n]+)", line (\d+) in ([\w<>]+)')
SOURCE_PATH = re.compile(r"[\w./-]+\.py")


def test_label(item):
    path = (
        item.path.relative_to(ROOT).as_posix()
        if item.path.is_relative_to(ROOT)
        else item.path.name
    )
    path = path if SOURCE_PATH.fullmatch(path) else "[test file]"
    # Parameter IDs can contain values from fixtures. Preserve their indices instead.
    names = item.nodeid.partition("[")[0].split("::")[1:]
    label = "::".join([path, *(name for name in names if name.isidentifier())])
    if hasattr(item, "callspec"):
        indices = (str(index + 1) for index in item.callspec.indices.values())
        label += f" [parameters {'.'.join(indices)}]"
    return label


class BackendWatchdog:
    def __init__(self, journal, stack, timeout):
        self.journal = journal
        self.stack = stack
        self.timeout = timeout
        self.test = None
        self.failed_phases = []

    def record(self, **fields):
        if self.test is not None:
            print(
                json.dumps({"test": self.test, **fields}), file=self.journal, flush=True
            )

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item):
        self.test = test_label(item)
        self.failed_phases = []
        self.record(phase="setup")
        started = time.monotonic()
        # The C watchdog can dump all Python threads even while a native call holds the GIL.
        faulthandler.dump_traceback_later(self.timeout, file=self.stack, exit=True)
        try:
            return (yield)
        finally:
            faulthandler.cancel_dump_traceback_later()
            self.record(
                seconds=round(time.monotonic() - started, 3),
                failed_phases=self.failed_phases,
            )
            self.test = None

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self):
        self.record(phase="call")

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_teardown(self):
        self.record(phase="teardown")

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed_phases.append(report.when)


def pytest_addoption(parser):
    parser.addoption("--prism-ci-raw-dir", type=Path)
    parser.addoption("--prism-test-timeout", type=int)


def pytest_configure(config):
    directory = config.getoption("--prism-ci-raw-dir")
    if directory is None:
        return
    journal = (directory / "events.jsonl").open("w", encoding="utf-8")
    stack = (directory / "watchdog.txt").open("wb")
    config.add_cleanup(journal.close)
    config.add_cleanup(stack.close)
    watchdog = BackendWatchdog(journal, stack, config.getoption("--prism-test-timeout"))
    config.pluginmanager.register(watchdog)


def stack_source(filename):
    path = Path(filename)
    if path.is_relative_to(ROOT / "backend" / "app") or path.is_relative_to(
        ROOT / "backend" / "tests"
    ):
        source = path.relative_to(ROOT).as_posix()
    elif "site-packages" in path.parts:
        source = Path(*path.parts[path.parts.index("site-packages") :]).as_posix()
    elif path.is_relative_to(STDLIB):
        source = "stdlib/" + path.relative_to(STDLIB).as_posix()
    else:
        return "[external source]"
    return source if SOURCE_PATH.fullmatch(source) else "[external source]"


def clean_stack(raw):
    """Rebuild the watchdog stack from location fields without copying raw paths or text."""
    lines = []
    for line in raw.splitlines()[1:]:
        if line.startswith(("Thread 0x", "Current thread 0x")):
            lines.append("Thread (most recent call first)")
        elif frame := FRAME.fullmatch(line):
            filename, number, function = frame.groups()
            lines.append(f"  {stack_source(filename)}:{number} in {function}")
        if len(lines) == STACK_LIMIT:
            lines.append("  [stack truncated]")
            break
    return "\n".join(lines)


def collect_report(directory, exit_code, test_timeout, suite_timeout, suite_expired):
    active = None
    finished = []
    journal = directory / "events.jsonl"
    if journal.exists():
        with journal.open(encoding="utf-8") as events:
            for line in events:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    # The watchdog may exit while a test phase is being written.
                    continue
                if "phase" in record:
                    active = record
                else:
                    finished.append(record)
                    active = None
    stack = directory / "watchdog.txt"
    raw_stack = ""
    if stack.exists():
        with stack.open(encoding="utf-8", errors="replace") as stream:
            raw_stack = stream.read(64 * 1024)
    timeout = None
    if raw_stack.startswith("Timeout ("):
        timeout = {"scope": "test", "seconds": test_timeout}
    elif suite_expired:
        timeout = {"scope": "suite", "seconds": suite_timeout}
    failures = [record for record in finished if record["failed_phases"]]
    slowest = sorted(finished, key=lambda record: (-record["seconds"], record["test"]))
    return {
        "exit_code": exit_code,
        "active_test": active,
        "timeout": timeout,
        "completed_tests": len(finished),
        "failed_tests": len(failures),
        "failures": failures[:DETAIL_LIMIT],
        "slowest": slowest[:DETAIL_LIMIT],
    }, clean_stack(raw_stack)


def render_summary(report):
    lines = [
        "### Backend test diagnostics",
        "",
        f"Pytest exited with code {report['exit_code']}.",
    ]
    if timeout := report["timeout"]:
        lines.append(
            f"The {timeout['scope']} exceeded its {timeout['seconds']}-second limit."
        )
    if active := report["active_test"]:
        lines.append(f"Interrupted during {active['phase']} of `{active['test']}`.")
    lines.append(
        f"{report['completed_tests']} tests completed and {report['failed_tests']} failed."
    )
    if report["failures"]:
        lines += ["", f"Failed tests (up to {DETAIL_LIMIT})", ""]
        for test in report["failures"]:
            lines.append(f"- `{test['test']}` ({', '.join(test['failed_phases'])})")
    if report["slowest"]:
        lines += ["", f"Slowest completed tests (up to {DETAIL_LIMIT})", ""]
        for test in report["slowest"]:
            lines.append(f"- {test['seconds']:.3f}s `{test['test']}`")
    return "\n".join(lines) + "\n"


def run_backend_ci(command, pytest_args, output, test_timeout, suite_timeout):
    output.mkdir(parents=True, exist_ok=True)
    stack_path = output / "watchdog.txt"
    stack_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="prism-backend-ci-") as temp:
        directory = Path(temp)
        # Pytest's built-in exception hook cancels the timer before fixture teardown.
        watchdog = [
            "-p",
            "no:faulthandler",
            "-p",
            "tools.backend_ci",
            "--prism-ci-raw-dir",
            temp,
            "--prism-test-timeout",
            str(test_timeout),
        ]
        expired = False
        try:
            process = subprocess.run(
                [*command, *watchdog, *pytest_args], cwd=ROOT, timeout=suite_timeout
            )
            exit_code = (
                process.returncode
                if process.returncode >= 0
                else 128 - process.returncode
            )
        except subprocess.TimeoutExpired:
            expired = True
            exit_code = 124
        report, stack = collect_report(
            directory, exit_code, test_timeout, suite_timeout, expired
        )
    (output / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    summary = render_summary(report)
    (output / "summary.md").write_text(summary, encoding="utf-8")
    if stack:
        stack_path.write_text(stack + "\n", encoding="utf-8")
    if exit_code:
        print(summary, flush=True)
    if summary_file := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary_file).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    return exit_code
