"""Validate CI performance settings without disclosing the baseline report."""

import argparse
import json
import os
from pathlib import Path

from load_regression import parse_report, threshold


def inspect(env):
    required = env.get("PRISM_REQUIRE_PERFORMANCE_BUDGETS", "").strip().lower()
    if required not in ("", "true", "false"):
        raise ValueError("PRISM_REQUIRE_PERFORMANCE_BUDGETS must be true or false")
    render = env.get("PRISM_RENDER_P95_MS", "")
    if render and (not render.isascii() or not render.isdecimal() or int(render) < 1):
        raise ValueError("PRISM_RENDER_P95_MS must be a positive integer")
    baseline = env.get("PRISM_LOAD_BASELINE_JSON", "")
    if baseline:
        try:
            parse_report(json.loads(baseline))
        except (ValueError, RecursionError):
            raise ValueError(
                "PRISM_LOAD_BASELINE_JSON must be a complete mixed-load report"
            ) from None
    for name in ("PRISM_LOAD_REGRESSION_PERCENT", "PRISM_LOAD_OPERATION_P95_SECONDS"):
        if env.get(name):
            try:
                threshold(env[name])
            except argparse.ArgumentTypeError:
                raise ValueError(
                    f"{name} must be a finite nonnegative number"
                ) from None
    missing = [
        name
        for name, value in (
            ("PRISM_RENDER_P95_MS", render),
            ("PRISM_LOAD_BASELINE_JSON", baseline),
        )
        if not value
    ]
    return missing, required == "true"


def main():
    try:
        missing, required = inspect(os.environ)
    except ValueError as exc:
        print(f"::error::{exc}")
        return 1
    lines = ["### Performance checks for full runs"]
    for key, label in (
        ("PRISM_RENDER_P95_MS", "Dashboard p95"),
        ("PRISM_LOAD_BASELINE_JSON", "Mixed load"),
    ):
        status = (
            "configured" if key not in missing else f"no limit enforced ({key} missing)"
        )
        lines.append(f"- {label} — {status}")
    if missing:
        level = "error" if required else "warning"
        print(f"::{level}::Missing performance settings — {', '.join(missing)}")
    summary = "\n".join(lines)
    print(summary)
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(path).open("a", encoding="utf-8") as stream:
            print(summary, file=stream)
    return int(bool(missing) and required)


if __name__ == "__main__":
    raise SystemExit(main())
