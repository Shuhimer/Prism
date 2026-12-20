"""Check candidate evidence and emit a compact, allowlisted decision record."""

import argparse
import json
import math
from pathlib import Path
import re
import sys

from load_regression import read_report


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def smoke_record(data, commit, image_id):
    expected = {
        "commit": commit,
        "image_id": image_id,
        "nonroot_readonly_api_worker_dispatcher": "passed",
        "demo_rows": 240,
        "chart_source_rows": 240,
        "signed_model_and_inference_rows": 240,
        "wide_ingest_columns": 1001,
    }
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or not re.fullmatch(
        r"sha256:[0-9a-f]{64}", image_id
    ):
        raise ValueError("Invalid revision or image ID")
    if any(data.get(k) != v for k, v in expected.items()):
        raise ValueError("Image check failed or belongs to a different candidate")
    return expected


def check(folder, commit, image_id, recovery_limit, age_limit, live):
    failures = []
    measurements = {}

    def read(name):
        path = folder / f"{name}.json"
        if path.is_symlink() or path.stat().st_size > 8 * 1024 * 1024:
            raise ValueError("Unexpected report")
        result = json.loads(path.read_text())
        if not isinstance(result, dict):
            raise ValueError("Expected an object")
        return result

    def verify(name, test):
        try:
            if test(read(name)):
                return
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
        ):
            pass
        failures.append(name)

    def recovery(report):
        elapsed, age = report["elapsed_seconds"], report["snapshot_age_seconds"]
        if not (number(elapsed) and number(age)):
            return False
        measurements.update(rehearsal_seconds=elapsed, snapshot_age_seconds=age)
        return (
            report["action"] == "rehearse"
            and report["status"] == report["result"]["status"] == "passed"
            and elapsed <= recovery_limit
            and age <= age_limit
        )

    def browser(report):
        times = report["cold_ready_ms"]
        if (
            not isinstance(times, list)
            or len(times) < 30
            or not all(map(number, times))
        ):
            return False
        p95 = sorted(times)[math.ceil(len(times) * 0.95) - 1]
        measurements.update(cold_p95_ms=p95, samples=len(times))
        return p95 <= 3000 and report["upload_profile_GETs"] == 1

    def agent(report, mode):
        cases = {"filtered_chart", "clarification", "apply_chart", "analysis_result"}
        results = report["results"]
        trials = 2 if mode == "self-test" else 1
        return (
            report["mode"] == mode
            and report["passed"] == report["total"] == len(results)
            and all(r["passed"] is True for r in results)
            and {(r["trial"], r["case"]) for r in results}
            >= {(i, name) for i in range(1, trials + 1) for name in cases}
        )

    verify("image-smoke", lambda data: smoke_record(data, commit, image_id))
    try:
        workload, timings = read_report(folder / "mixed-load.json")
        if workload["rounds"] < 3:
            raise ValueError("At least three rounds required")
        measurements.update(rounds=workload["rounds"], load_p95_seconds=timings)
    except (OSError, TypeError, ValueError, KeyError, OverflowError):
        failures.append("mixed-load")
    verify("recovery", recovery)
    verify("workspace", browser)
    verify("agent", lambda r: agent(r, "self-test"))
    if live:
        verify("provider", lambda r: agent(r, "live"))
    for engine in ("polars", "duckdb"):
        verify(
            f"benchmark-{engine}",
            lambda r: r["passed"] is True
            and r["execution_engine"] == engine
            and type(r["rows"]) is int
            and r["rows"] >= 100_000_001
            and number(r["peak_rss_mib"])
            and 0 < r["peak_rss_mib"] < 2048,
        )
    return {
        "evidence": "incomplete" if failures else "passed",
        "commit": commit,
        "image_id": image_id,
        "failed_or_missing": failures,
        "skipped": [] if live else ["provider"],
        "measurements": measurements,
        "limits_seconds": {"rehearsal": recovery_limit, "snapshot_age": age_limit},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--image-id", required=True)
    parser.add_argument("--max-rehearsal-seconds", type=int, required=True)
    parser.add_argument("--max-snapshot-age-seconds", type=int, required=True)
    parser.add_argument("--require-live", action="store_true")
    args = parser.parse_args()
    if min(args.max_rehearsal_seconds, args.max_snapshot_age_seconds) <= 0:
        parser.error("Recovery limits must be positive")
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit) or not re.fullmatch(
        r"sha256:[0-9a-f]{64}", args.image_id
    ):
        parser.error("Expected full commit and sha256 Docker image ID")
    report = check(
        args.folder,
        args.commit,
        args.image_id,
        args.max_rehearsal_seconds,
        args.max_snapshot_age_seconds,
        args.require_live,
    )
    print(json.dumps(report, indent=2))
    return int(bool(report["failed_or_missing"]))


if __name__ == "__main__":
    sys.exit(main())
