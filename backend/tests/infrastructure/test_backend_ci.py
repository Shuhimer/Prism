"""Check the backend CI watchdog and its allowlisted evidence in a child process."""

import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap


ROOT = Path(__file__).resolve().parents[3]
RUN_CI = """
import sys
from pathlib import Path
from tools.backend_ci import run_backend_ci

raise SystemExit(run_backend_ci(
    [sys.executable, '-m', 'pytest', sys.argv[1]],
    ['-q'], Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
))
"""


def run_probe(tmp_path, source, *, test_timeout=1, suite_timeout=20):
    test_file = tmp_path / "test_probe.py"
    test_file.write_text(textwrap.dedent(source), encoding="utf-8")
    output = tmp_path / "evidence"
    summary = tmp_path / "step-summary.md"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            RUN_CI,
            str(test_file),
            str(output),
            str(test_timeout),
            str(suite_timeout),
        ],
        cwd=ROOT,
        env=os.environ | {"GITHUB_STEP_SUMMARY": str(summary)},
        capture_output=True,
        text=True,
        timeout=suite_timeout + 5,
    )
    assert (output / "report.json").exists(), result.stdout + result.stderr
    assert summary.read_text() == (output / "summary.md").read_text()
    return result.returncode, json.loads((output / "report.json").read_text()), output


def test_watchdog_identifies_hanging_fixture_teardown_after_test_failure(tmp_path):
    status, report, output = run_probe(
        tmp_path,
        """
        from threading import Event, Thread
        import pytest

        def background_wait():
            Event().wait()

        @pytest.fixture
        def service():
            worker = Thread(target=background_wait, daemon=True)
            worker.start()
            yield
            worker.join()

        def test_hangs_in_teardown(service):
            assert False

        def test_never_reached():
            pass
    """,
    )
    assert status != 0
    assert report["timeout"] == {"scope": "test", "seconds": 1}
    assert report["active_test"] == {
        "test": "test_probe.py::test_hangs_in_teardown",
        "phase": "teardown",
    }
    assert report["completed_tests"] == 0
    stack = (output / "watchdog.txt").read_text()
    assert stack.count("Thread (most recent call first)") >= 2
    assert "in service" in stack
    assert "in background_wait" in stack
    assert str(tmp_path) not in stack


def test_completed_tests_keep_bounded_timings_without_fixture_values(tmp_path):
    status, report, output = run_probe(
        tmp_path,
        """
        import pytest

        @pytest.mark.parametrize('value', range(12), ids=lambda x: f'private-token-{x}')
        def test_cases(value):
            assert value != 4, 'private assertion data'
    """,
    )
    assert status == 1
    assert report["timeout"] is None
    assert report["active_test"] is None
    assert report["completed_tests"] == 12
    assert report["failed_tests"] == 1
    assert report["failures"][0]["test"] == "test_probe.py::test_cases [parameters 5]"
    assert report["failures"][0]["failed_phases"] == ["call"]
    assert len(report["slowest"]) == 10
    assert {path.name for path in output.iterdir()} == {"summary.md", "report.json"}
    for path in output.iterdir():
        content = path.read_text()
        assert "private-token" not in content
        assert "private assertion data" not in content


def test_suite_deadline_keeps_evidence_if_collection_hangs(tmp_path):
    status, report, output = run_probe(
        tmp_path,
        """
        from threading import Event

        Event().wait()
    """,
        suite_timeout=1,
    )
    assert status == 124
    assert report["timeout"] == {"scope": "suite", "seconds": 1}
    assert report["active_test"] is None
    assert "suite exceeded its 1-second limit" in (output / "summary.md").read_text()
