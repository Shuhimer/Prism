"""Exercise the same scope classifier and final assertion as GitHub Actions."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "files,code,full,audit",
    [
        ([], True, True, True),
        (["README.md", "docs/report.png"], False, False, False),
        (["frontend/tests/ui/demo.test.mjs"], True, False, False),
        (["docs/help.md", "Makefile"], True, True, False),
        (["frontend/src/App.tsx"], True, True, False),
        (["backend/requirements-runtime.lock"], True, True, True),
        (["backend/requirements-dev.lock"], True, True, True),
        (["backend/requirements-trino.lock"], True, True, False),
        (["backend/pyproject.toml"], True, True, True),
        (["backend/security-exceptions.toml"], True, True, True),
        (["tools/audit_dependencies.py"], True, True, True),
        (["frontend/package-lock.json"], True, True, True),
        (["frontend/package.json"], True, True, True),
        (["tools/performance_policy.py"], True, True, True),
        (["tools/load_regression.py"], True, True, True),
        (["tools/render_latency.py"], True, True, True),
        ([".github/workflows/security-audit.yml"], True, True, True),
        ([".github/workflows/trino-security-audit.yml"], True, True, False),
        (["unknown\nfile"], True, True, False),
    ],
)
def test_merge_checks(files, code, full, audit):
    flags = subprocess.check_output(
        ["python3", "tools/ci_scope.py"], cwd=ROOT, input="\0".join(files), text=True
    )
    assert flags.splitlines() == [
        f"code={str(code).lower()}",
        f"full={str(full).lower()}",
        f"audit={str(audit).lower()}",
    ]
    states = dict(
        CHANGES="success",
        CHECKS="success",
        CODE=str(code).lower(),
        FULL=str(full).lower(),
        AUDIT=str(audit).lower(),
        SECURITY_AUDIT="success" if audit else "skipped",
        BACKEND="success" if code else "skipped",
        FRONTEND="success" if code else "skipped",
        CLUSTER="success" if full else "skipped",
        BROWSER="success" if full else "skipped",
    )

    def passes(**changes):
        return (
            subprocess.run(
                ["bash", "tools/ci_gate.sh"],
                cwd=ROOT,
                env=os.environ | states | changes,
            ).returncode
            == 0
        )

    assert passes()
    for name in states:
        assert not passes(**{name: "cancelled"})
    assert not passes(SECURITY_AUDIT="failure")
    assert not passes(SECURITY_AUDIT="")
    assert not passes(SECURITY_AUDIT="skipped" if audit else "success")
    assert not passes(BACKEND="failure")
    if full:
        assert not passes(CLUSTER="skipped")
