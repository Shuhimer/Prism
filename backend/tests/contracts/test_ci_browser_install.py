"""A slow Ubuntu mirror must cost one bounded attempt, not the whole CI job."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SLOW = "http://slow.example/ubuntu/\tpriority:1\n"
GOOD = "https://good.example/ubuntu/\tpriority:2\n"


def install(tmp_path, mirrors):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    listing, calls = tmp_path / "mirrors.txt", tmp_path / "calls"
    listing.write_text(mirrors)
    scripts = {
        "sudo": 'exec "$@"',
        # Downloads hang while the slow mirror is listed first.
        "python": 'echo "$* ${APT_CONFIG:+download}" >> "$CALLS"\n'
        'if [ -n "${APT_CONFIG:-}" ] && head -1 "$PRISM_APT_MIRRORS" | grep -q slow; then'
        " sleep 30; fi",
    }
    for name, body in scripts.items():
        path = bin_dir / name
        path.write_text(f"#!/usr/bin/env bash\n{body}\n")
        path.chmod(0o755)
    result = subprocess.run(
        ["bash", str(ROOT / "tools/install_ci_browser.sh")],
        env=os.environ
        | {
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "CALLS": str(calls),
            "PRISM_APT_MIRRORS": str(listing),
            "PRISM_APT_LIMITS": "1 1",
        },
        capture_output=True,
        text=True,
        timeout=20,
    )
    return result, listing.read_text(), calls.read_text().splitlines()


DOWNLOAD = "-m playwright install-deps chromium download"
INSTALL = ["-m playwright install-deps chromium ", "-m playwright install chromium "]


@pytest.mark.parametrize(
    "mirrors,attempts", [(GOOD, 1), (GOOD + SLOW, 1), (SLOW + GOOD, 2)]
)
def test_slow_mirror_is_dropped_before_the_retry(tmp_path, mirrors, attempts):
    result, left, calls = install(tmp_path, mirrors)
    assert result.returncode == 0, result.stderr
    assert calls == [DOWNLOAD] * attempts + INSTALL
    assert left == (GOOD if attempts == 2 else mirrors)


def test_unavailable_packages_fail_and_keep_the_last_mirror(tmp_path):
    result, left, calls = install(tmp_path, SLOW)
    assert result.returncode == 1
    assert calls == [DOWNLOAD] * 2
    assert left == SLOW
