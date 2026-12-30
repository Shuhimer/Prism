"""Audit every pin in a Python lock and allow only reviewed, unexpired exceptions."""

import argparse
from datetime import UTC, date, datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

from packaging.utils import canonicalize_name

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_dependency_locks import ROOT, pins  # noqa: E402

EXCEPTIONS = ROOT / "backend/security-exceptions.toml"
FIELDS = {"id", "package", "version", "owner", "accepted", "expires", "reason"}
MAX_DAYS = 30
WARN_DAYS = 7


def load_exceptions(path):
    entries = tomllib.loads(path.read_text(encoding="utf-8")).get("exception", [])
    seen = set()
    for entry in entries:
        if set(entry) != FIELDS:
            raise ValueError(f"Exception fields must be exactly {sorted(FIELDS)}")
        for name in FIELDS - {"accepted", "expires"}:
            if not isinstance(entry[name], str) or not entry[name].strip():
                raise ValueError(f"Exception {name} must be non-empty text")
        for name in ("accepted", "expires"):
            if type(entry[name]) is not date:
                raise ValueError(f"Exception {name} must be a date")
        if not 0 < (entry["expires"] - entry["accepted"]).days <= MAX_DAYS:
            raise ValueError(f"{entry['id']} must expire within {MAX_DAYS} days")
        key = (entry["id"], canonicalize_name(entry["package"]))
        if key in seen:
            raise ValueError(f"Duplicate exception: {entry['id']}")
        seen.add(key)
    return entries


def evaluate(report, expected, exceptions, today):
    """Return (errors, notices). An empty error list means the lock is acceptable."""
    errors, notices = [], []
    audited = {}
    findings = []
    for item in report["dependencies"]:
        name = canonicalize_name(item["name"])
        if "skip_reason" in item:
            errors.append(f"{name} was not audited: {item['skip_reason']}")
            continue
        audited[name] = item["version"]
        findings += [(name, item["version"], vuln) for vuln in item["vulns"]]
    # pip-audit silently ignores nested requirement files, so compare the full set.
    if audited != expected:
        differing = sorted(
            name
            for name in audited.keys() | expected.keys()
            if audited.get(name) != expected.get(name)
        )
        errors.append(f"Audit does not match the lock: {', '.join(differing[:10])}")

    used = set()
    for name, version, vuln in findings:
        ids = {vuln["id"], *vuln.get("aliases", [])}
        label = f"{name} {version} {vuln['id']}"
        match = next(
            (
                index
                for index, entry in enumerate(exceptions)
                if entry["id"] in ids and canonicalize_name(entry["package"]) == name
            ),
            None,
        )
        fixes = ", ".join(vuln.get("fix_versions", []))
        if match is None:
            errors.append(f"{label} is not accepted. Fixed in: {fixes or 'no release'}")
            continue
        used.add(match)
        entry = exceptions[match]
        remaining = (entry["expires"] - today).days
        if entry["version"] != version:
            errors.append(f"{label}: the exception covers {entry['version']}")
        elif fixes:
            errors.append(f"{label}: upgrade to a fixed release ({fixes})")
        elif today < entry["accepted"]:
            errors.append(f"{label}: the exception starts on {entry['accepted']}")
        elif remaining < 0:
            errors.append(f"{label}: the exception expired on {entry['expires']}")
        else:
            level = "warning" if remaining <= WARN_DAYS else "notice"
            notices.append((level, f"{label} accepted until {entry['expires']}"))
    for index, entry in enumerate(exceptions):
        if index not in used:
            errors.append(f"{entry['id']} no longer applies. Remove the exception")
    return errors, notices


def audit(expected):
    with tempfile.TemporaryDirectory() as directory:
        lock = Path(directory) / "requirements.txt"
        lock.write_text("".join(f"{n}=={v}\n" for n, v in sorted(expected.items())))
        result = subprocess.run(
            [
                *(sys.executable, "-m", "pip_audit", "--strict", "--no-deps"),
                *("--disable-pip", "--format", "json", "-r", str(lock)),
            ],
            stdout=subprocess.PIPE,
            text=True,
            timeout=600,
        )
    # Exit code 1 means either findings or a failed audit. Only findings produce JSON.
    if result.returncode not in (0, 1) or not result.stdout.strip():
        raise RuntimeError(f"pip-audit failed with exit code {result.returncode}")
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    args = parser.parse_args()
    exceptions = load_exceptions(EXCEPTIONS)
    expected = pins(args.lock)
    errors, notices = evaluate(
        audit(expected), expected, exceptions, datetime.now(UTC).date()
    )
    for level, message in notices:
        print(f"::{level} title=Accepted advisory::{message}")
    for message in errors:
        print(f"::error title=Dependency audit::{message}")
    print(
        f"Audited {len(expected)} pins: {len(notices)} accepted, {len(errors)} errors"
    )
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
