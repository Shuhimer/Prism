"""Accepted advisories stay narrow, temporary and true for the application code."""

from datetime import date, timedelta
import importlib.util
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "audit_dependencies", ROOT / "tools/audit_dependencies.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

START = date(2026, 1, 1)
END = START + timedelta(days=30)
LOCK = {"demo": "1.0", "other": "2.0"}


def entry(**changes):
    return (
        dict(
            id="GHSA-demo",
            package="demo",
            version="1.0",
            owner="owner",
            accepted=START,
            expires=END,
            reason="Not reachable",
        )
        | changes
    )


def report(fixes=(), demo="1.0", vulns=None):
    vuln = {"id": "CVE-demo", "aliases": ["GHSA-demo"], "fix_versions": list(fixes)}
    found = [vuln] if vulns is None else vulns
    return {
        "dependencies": [
            {"name": "Demo", "version": demo, "vulns": found},
            {"name": "other", "version": "2.0", "vulns": []},
        ]
    }


def test_exception_is_accepted_through_its_last_day_with_a_warning():
    assert audit.evaluate(report(), LOCK, [entry()], START) == (
        [],
        [("notice", f"demo 1.0 CVE-demo accepted until {END}")],
    )
    errors, notices = audit.evaluate(report(), LOCK, [entry()], END)
    assert not errors and notices[0][0] == "warning"


@pytest.mark.parametrize(
    "found,lock,exceptions,today,message",
    [
        (report(), LOCK, [], START, "not accepted"),
        (report(), LOCK, [entry(package="other")], START, "not accepted"),
        (report(), LOCK, [entry()], END + timedelta(days=1), "expired"),
        (report(), LOCK, [entry()], START - timedelta(days=1), "starts on"),
        (report(fixes=["1.1"]), LOCK, [entry()], START, "upgrade"),
        (report(demo="1.1"), LOCK | {"demo": "1.1"}, [entry()], START, "covers 1.0"),
        (report(vulns=[]), LOCK, [entry()], START, "no longer applies"),
        (report(vulns=[]), LOCK | {"nested": "1"}, [], START, "nested"),
        (
            {"dependencies": [{"name": "demo", "skip_reason": "missing"}]},
            {},
            [],
            START,
            "not audited",
        ),
    ],
)
def test_audit_rejects_unreviewed_or_stale_state(
    found, lock, exceptions, today, message
):
    errors, _ = audit.evaluate(found, lock, exceptions, today)
    assert any(message in error for error in errors), errors


@pytest.mark.parametrize(
    "old,new",
    [
        ("expires = 2026-01-31", "expires = 2026-02-01"),
        ("expires = 2026-01-31", "expires = 2026-01-01"),
        ("expires = 2026-01-31", 'expires = "2026-01-31"'),
        ('owner = "owner"', 'owner = " "'),
        ('owner = "owner"\n', ""),
    ],
)
def test_exception_file_requires_an_owner_reason_and_short_expiry(tmp_path, old, new):
    text = (
        '[[exception]]\nid = "GHSA-demo"\npackage = "demo"\nversion = "1.0"\n'
        'owner = "owner"\naccepted = 2026-01-01\nexpires = 2026-01-31\n'
        'reason = "Not reachable"\n'
    )
    path = tmp_path / "exceptions.toml"
    path.write_text(text)
    assert audit.load_exceptions(path) == [entry()]
    path.write_text(text + text)
    with pytest.raises(ValueError, match="Duplicate"):
        audit.load_exceptions(path)
    path.write_text(text.replace(old, new))
    with pytest.raises(ValueError):
        audit.load_exceptions(path)


def test_shipped_exceptions_match_the_runtime_lock():
    lock = audit.pins(ROOT / "backend/requirements-runtime.lock")
    for item in audit.load_exceptions(audit.EXCEPTIONS):
        assert lock[item["package"]] == item["version"]


def test_application_code_cannot_reach_accepted_vulnerabilities():
    """Remove a pattern only together with its entry in security-exceptions.toml."""
    unsafe = re.compile(
        r"ImageMath|pred_contrib|model_from_string|model_file|model_str|\bBooster\b"
    )
    used = [
        f"{path.relative_to(ROOT)}: {match.group()}"
        for folder in ("backend/app", "deploy")
        for path in sorted((ROOT / folder).rglob("*.py"))
        for match in unsafe.finditer(path.read_text(encoding="utf-8"))
    ]
    assert not used, used
