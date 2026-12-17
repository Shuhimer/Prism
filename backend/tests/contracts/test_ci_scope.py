"""Exercise the same scope classifier and final assertion as GitHub Actions."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "files,code,full",
    [
        ([], True, True),
        (["README.md", "docs/report.png"], False, False),
        (["frontend/tests/ui/demo.test.mjs"], True, False),
        (["docs/help.md", "Makefile"], True, True),
        (["frontend/src/App.tsx"], True, True),
        (["backend/requirements-runtime.lock"], True, True),
        (["unknown\nfile"], True, True),
    ],
)
def test_merge_checks(files, code, full):
    flags = subprocess.check_output(
        ["python3", "tools/ci_scope.py"], cwd=ROOT, input="\0".join(files), text=True
    )
    assert flags.splitlines() == [f"code={str(code).lower()}", f"full={str(full).lower()}"]
    states = dict(
        CHANGES="success",
        CHECKS="success",
        CODE=str(code).lower(),
        FULL=str(full).lower(),
        BACKEND="success" if code else "skipped",
        FRONTEND="success" if code else "skipped",
        CLUSTER="success" if full else "skipped",
        BROWSER="success" if full else "skipped",
    )

    def passes(**changes):
        return subprocess.run(
            ["bash", "tools/ci_gate.sh"], cwd=ROOT, env=os.environ | states | changes
        ).returncode == 0

    assert passes()
    for name in states:
        assert not passes(**{name: "cancelled"})
    assert not passes(BACKEND="failure")
    if full:
        assert not passes(CLUSTER="skipped")
