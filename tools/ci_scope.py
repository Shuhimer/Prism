"""Select product checks and dependency audits from a NUL-delimited PR diff."""

import sys
from pathlib import PurePosixPath

AUDIT_PATHS = {
    ".github/workflows/ci.yml",
    ".github/main-ruleset.json",
    ".github/workflows/health.yml",
    ".github/workflows/scale.yml",
    ".github/workflows/security-audit.yml",
    "Dockerfile",
    "backend/pyproject.toml",
    "backend/security-exceptions.toml",
    "frontend/.npmrc",
    "frontend/npm-shrinkwrap.json",
    "frontend/package-lock.json",
    "frontend/package.json",
    "tools/audit_dependencies.py",
    "tools/check_dependency_locks.py",
    "tools/ci_gate.sh",
    "tools/performance_policy.py",
    "tools/load_regression.py",
    "tools/render_latency.py",
    "tools/ci_scope.py",
}


def scope(paths):
    code = full = audit = not paths
    for name in paths:
        if name in AUDIT_PATHS or (
            name.startswith("backend/requirements")
            and name != "backend/requirements-trino.lock"
        ):
            audit = True
        path = PurePosixPath(name)
        if path.suffix == ".md" or (
            name.startswith("docs/") and path.suffix in {".webp", ".png", ".jpg"}
        ):
            continue
        code = True
        if not name.startswith(("frontend/tests/", "backend/tests/unit/")):
            full = True
    return code, full, audit


if __name__ == "__main__":
    files = sys.stdin.buffer.read().decode("utf-8", "surrogateescape").rstrip("\0")
    code, full, audit = scope(files.split("\0") if files else [])
    print(f"code={str(code).lower()}")
    print(f"full={str(full).lower()}")
    print(f"audit={str(audit).lower()}")
