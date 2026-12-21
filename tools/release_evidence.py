"""Validate bound release evidence and emit an allowlisted decision record."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import sys
from xml.etree import ElementTree

from agent_quality import CASES
from load_regression import compare_reports, nonnegative_number, parse_report, positive_int, threshold


REPORTS = (
    "image-smoke.json", "mixed-load.json", "recovery.json", "workspace.json",
    "agent.json", "benchmark-polars.json", "benchmark-duckdb.json",
    "cluster.xml", "operations.json", "provider.json", "trino.xml",
)
CLUSTER_TESTS = {
    "migration-fixture": {
        ("backend.tests.cluster.test_migration_upgrade", "test_v1_upgrade_is_repeatable_and_preserves_boards"),
    },
    "retry": {
        ("backend.tests.cluster.test_cluster", "test_worker_death_recovers_without_duplicate_dataset"),
        ("backend.tests.cluster.test_cluster", "test_broker_outage_keeps_accepted_job"),
    },
    "tracing": {
        ("backend.tests.cluster.test_cache_scheduling", "test_request_trace_survives_dispatch_and_worker_retry"),
    },
    "access-fixtures": {
        ("backend.tests.cluster.test_accounts_cluster", "test_accounts_cross_pod_permissions_and_suspended_jobs"),
        ("backend.tests.cluster.test_mcp_quota", "test_mcp_quota_is_atomic_and_isolated_across_replicas"),
    },
}
TRINO_TEST = {
    ("backend.tests.local_services.test_sql", "test_sql_database_roundtrip[trino]"),
}
RECOVERY_CHECKS = {
    "restored_object_checksums": ("failed", "checked"),
    "database_inventory": ("mismatched_tables", "tables"),
    "access_grants": ("mismatched_tables", "tables"),
    "database_object_references": ("missing", "references"),
    "object_descriptor_bindings": ("failed", "checked"),
    "migration_readiness": ("missing_migrations", None),
    "asset_references": ("missing", "checked_dataset_references"),
    "model_signatures": ("failed", "checked"),
}
RECOVERY_KEYS = {"prism_ai_models_key", "prism_connections_key", "prism_smtp_key"}
OPERATIONS_CHECKS = {
    "dependency-audits", "previous-release-migration", "cross-replica-tracing",
    "restored-application", "rollback", "access", "visual-review", "database-postgresql",
}
DOCUMENT_ERRORS = (
    OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, ElementTree.ParseError,
)
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}")
COMMIT = re.compile(r"[0-9a-f]{40}")
IMAGE = re.compile(r"sha256:[0-9a-f]{64}")
DIGEST = re.compile(r"[0-9a-f]{64}")
MANIFEST = "manifest.json"
MAX_REPORT_BYTES = 8 * 1024 * 1024


def token(value):
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def identity(commit, image_id):
    if not COMMIT.fullmatch(commit) or not IMAGE.fullmatch(image_id):
        raise ValueError("Expected a full commit and sha256 Docker image ID")
    return {"commit": commit, "image_id": image_id}


def smoke_record(data, commit, image_id):
    expected = {
        **identity(commit, image_id),
        "nonroot_readonly_api_worker_dispatcher": "passed",
        "demo_rows": 240,
        "chart_source_rows": 240,
        "signed_model_and_inference_rows": 240,
        "wide_ingest_columns": 1001,
    }
    if any(type(data.get(k)) is not type(v) or data[k] != v for k, v in expected.items()):
        raise ValueError("Image check failed or belongs to a different candidate")
    return expected


def read_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_REPORT_BYTES:
        raise ValueError("Evidence must be a nonempty, bounded regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_REPORT_BYTES + 1)
    if len(data) > MAX_REPORT_BYTES:
        raise ValueError("Evidence exceeds the size limit")
    return data


def report_object(data):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate report field")
            result[key] = value
        return result

    result = json.loads(data, object_pairs_hook=unique_object)
    if not isinstance(result, dict):
        raise ValueError("Expected an object")
    return result


def read_manifest(folder, role, expected_identity=None, image_digest=None):
    report = report_object(read_file(folder / MANIFEST))
    source = identity(report["commit"], report["image_id"])
    if expected_identity is not None and source != expected_identity:
        raise ValueError("Manifest identity does not match the requested candidate")
    if image_digest is not None and report.get("image_digest") != image_digest:
        raise ValueError("Manifest registry digest does not match the requested candidate")
    allowed_reports = {"mixed-load.json"} if role == "baseline" else set(REPORTS)
    files = report["reports"]
    if (
        type(report.get("schema_version")) is not int or report["schema_version"] != 1
        or report.get("role") != role or not token(report.get("environment"))
        or not isinstance(files, dict) or not files.keys() <= allowed_reports
        or not all(isinstance(digest, str) and DIGEST.fullmatch(digest) for digest in files.values())
    ):
        raise ValueError("Invalid evidence manifest")
    return report


def read_bound(folder, manifest, filename):
    data = read_file(folder / filename)
    if hashlib.sha256(data).hexdigest() != manifest["reports"][filename]:
        raise ValueError("Report differs from the bound evidence")
    return data


def read_junit(data):
    root = ElementTree.fromstring(data)
    if root.tag not in {"testsuites", "testsuite"}:
        raise ValueError("Expected a pytest JUnit report")
    cases = {}
    for case in root.iter("testcase"):
        classname = case.get("classname", "").removeprefix("backend.")
        key = (f"backend.{classname}", case.get("name"))
        if key in cases:
            raise ValueError("Duplicate JUnit test case")
        cases[key] = not any(child.tag in {"error", "failure", "skipped"} for child in case)
    return cases


def recovery_passed(report, recovery_limit, age_limit, measurements):
    elapsed, age = report["elapsed_seconds"], report["snapshot_age_seconds"]
    if not nonnegative_number(elapsed) or not nonnegative_number(age):
        raise ValueError("Invalid recovery measurements")
    measurements.update(rehearsal_seconds=elapsed, snapshot_age_seconds=age)
    result = report["result"]
    if (
        report["action"] != "rehearse" or report["status"] != "passed"
        or result["status"] != "passed" or report.get("target_may_be_partial") is not False
        or elapsed > recovery_limit or age > age_limit
    ):
        raise ValueError("Recovery rehearsal failed or exceeded limits")
    checks = {}
    for check in result["checks"]:
        name = check["check"]
        if name in checks:
            raise ValueError("Duplicate recovery check")
        status = check["status"]
        if status != "passed" and not (
            name in RECOVERY_KEYS and status == "not_applicable"
            and type(check.get("checked")) is int and check["checked"] == 0
        ):
            raise ValueError("Recovery verification did not pass")
        checks[name] = check
    for name, (error_count, sample_count) in RECOVERY_CHECKS.items():
        check = checks[name]
        if type(check.get(error_count)) is not int or check[error_count] != 0:
            raise ValueError("Recovery verification reported errors")
        if sample_count is not None and not positive_int(check.get(sample_count)):
            raise ValueError("Required recovery fixture contained no samples")
    for name in RECOVERY_KEYS:
        check = checks[name]
        if type(check.get("failed")) is not int or check["failed"] != 0:
            raise ValueError("Restored credentials did not verify")
        if check["status"] == "passed" and not positive_int(check.get("checked")):
            raise ValueError("No restored credentials were verified")
    return True


def browser_passed(report, measurements):
    times = report["cold_ready_ms"]
    if not isinstance(times, list) or len(times) < 30 or not all(map(nonnegative_number, times)):
        raise ValueError("Insufficient browser timing samples")
    p95 = sorted(times)[math.ceil(len(times) * 0.95) - 1]
    measurements.update(cold_p95_ms=p95, samples=len(times))
    if (
        not 0 < p95 <= 3000
        or type(report.get("upload_profile_GETs")) is not int
        or report["upload_profile_GETs"] != 1
    ):
        raise ValueError("Workspace timing or upload budget exceeded")
    assets = report["assets"]
    if not isinstance(assets, list) or not assets:
        raise ValueError("Cold workspace assets were not measured")
    for asset in assets:
        if (
            not nonnegative_number(asset["transferred"]) or not nonnegative_number(asset["decoded"])
            or "/Dashboard-" in asset["name"] or "/ChartView-" in asset["name"]
        ):
            raise ValueError("Cold workspace loaded unexpected assets")
    if not 0 < sum(a["transferred"] for a in assets) < sum(a["decoded"] for a in assets):
        raise ValueError("Cold workspace assets were not compressed")
    return True


def agent_passed(report, mode):
    results = report["results"]
    min_trials = 2 if mode == "self-test" else 1
    if (
        report["mode"] != mode or not isinstance(results, list)
        or not positive_int(report["passed"]) or not positive_int(report["total"])
        or report["passed"] != report["total"] or report["total"] != len(results)
    ):
        return False
    seen = set()
    for result in results:
        trial, case = result["trial"], result["case"]
        checks = result["checks"]
        if (
            not positive_int(trial) or case not in CASES or result["passed"] is not True
            or not isinstance(checks, dict) or not checks
            or not all(outcome is True for outcome in checks.values())
            or mode == "live" and not positive_int(result.get("model_calls"))
            or (trial, case) in seen
        ):
            return False
        seen.add((trial, case))
    trials, partial = divmod(len(seen), len(CASES))
    return not partial and trials >= min_trials and seen == {
        (i, name) for i in range(1, trials + 1) for name in CASES
    }


def operations_record(report, previous_digest, required, optional):
    owners, checks = report["owners"], report["checks"]
    if (
        not isinstance(owners, dict) or set(owners) != {"release", "qa", "operations", "rollback"}
        or not all(map(token, owners.values())) or not isinstance(checks, dict)
        or checks.keys() != required | optional
    ):
        raise ValueError("Incomplete ownership or check inventory")
    if checks["previous-release-migration"].get("previous_image_digest") != previous_digest:
        raise ValueError("Migration did not use the approved previous release")
    rollback = checks["rollback"]
    if (
        rollback.get("previous_image_digest") != previous_digest
        or rollback.get("method") not in {"image-rollback", "restore-and-rollback"}
    ):
        raise ValueError("Rollback was not rehearsed with the approved previous image")
    skipped = []
    failures = []
    for name, result in sorted(checks.items()):
        status = result["status"]
        if not token(result["owner"]) or not token(result["evidence_ref"]):
            failures.append(name)
        elif name in optional and status == "skipped" and result.get("reason") == "outside-release-scope":
            skipped.append({"check": name, "owner": result["owner"], "reason": result["reason"]})
        elif status != "passed":
            failures.append(name)
    return owners, skipped, failures


def check(folder, baseline, baseline_expected, candidate, image_digest, previous_digest, recovery_limit, age_limit,
          load_limits, live, trino, database_drivers):
    failures = []
    measurements = {}
    owners, skipped = {}, []
    baseline_identity = None
    required = OPERATIONS_CHECKS | {f"database-{driver}" for driver in database_drivers}
    optional = set()
    for name, enabled in (("provider", live), ("trino", trino)):
        (required if enabled else optional).add(name)

    try:
        manifest = read_manifest(folder, "candidate", candidate, image_digest)
    except DOCUMENT_ERRORS:
        manifest = None
        failures.append("candidate-manifest")
    try:
        base_manifest = read_manifest(baseline, "baseline", baseline_expected)
        baseline_identity = identity(base_manifest["commit"], base_manifest["image_id"])
        if baseline_identity["image_id"] == candidate["image_id"]:
            raise ValueError("Baseline and candidate must use different images")
        if manifest is not None and base_manifest["environment"] != manifest["environment"]:
            raise ValueError("Baseline and candidate must share the recorded load environment")
        base_load = parse_report(report_object(read_bound(baseline, base_manifest, "mixed-load.json")))
    except DOCUMENT_ERRORS:
        base_load = None
        failures.append("baseline")

    if manifest is not None:
        def raw(filename):
            return read_bound(folder, manifest, filename)

        def report(name):
            return report_object(raw(f"{name}.json"))

        def verify(name, predicate):
            try:
                if predicate(report(name)):
                    return
            except DOCUMENT_ERRORS:
                pass
            failures.append(name)

        verify("image-smoke", lambda r: smoke_record(r, **candidate))
        try:
            workload, timings = candidate_load = parse_report(report("mixed-load"))
            if workload["rounds"] < 3:
                raise ValueError("At least three rounds are required")
            measurements.update(rounds=workload["rounds"], load_p95_seconds=timings)
        except DOCUMENT_ERRORS:
            candidate_load = None
            failures.append("mixed-load")
        if base_load is not None and candidate_load is not None:
            try:
                comparison = compare_reports(base_load, candidate_load, **load_limits)
                measurements["load_comparison"] = comparison
                if not comparison["passed"]:
                    failures.append("load-regression")
            except ValueError:
                failures.append("load-regression")

        verify("recovery", lambda r: recovery_passed(r, recovery_limit, age_limit, measurements))
        verify("workspace", lambda r: browser_passed(r, measurements))
        verify("agent", lambda r: agent_passed(r, "self-test"))
        for engine in ("polars", "duckdb"):
            verify(
                f"benchmark-{engine}",
                lambda r: r["passed"] is True and r["execution_engine"] == engine
                and type(r["rows"]) is int and r["rows"] >= 100_000_001
                and nonnegative_number(r["peak_rss_mib"]) and 0 < r["peak_rss_mib"] < 2048,
            )
        try:
            cluster_results = read_junit(raw("cluster.xml"))
        except DOCUMENT_ERRORS:
            cluster_results = {}
        for name, cases in CLUSTER_TESTS.items():
            if any(cluster_results.get(case) is not True for case in cases):
                failures.append(name)

        try:
            owners, skipped, failed_checks = operations_record(report("operations"), previous_digest, required, optional)
            failures.extend(failed_checks)
        except DOCUMENT_ERRORS:
            failures.append("operations")
        skipped_checks = {item["check"] for item in skipped}
        if live or "provider.json" in manifest["reports"] or ("provider" not in skipped_checks and owners):
            verify("provider", lambda r: agent_passed(r, "live"))
        if trino or "trino.xml" in manifest["reports"] or ("trino" not in skipped_checks and owners):
            try:
                trino_results = read_junit(raw("trino.xml"))
                if any(trino_results.get(case) is not True for case in TRINO_TEST):
                    raise ValueError("Live Trino test did not pass")
            except DOCUMENT_ERRORS:
                failures.append("trino")
        for name, filename in (("provider", "provider.json"), ("trino", "trino.xml")):
            if name in skipped_checks and filename in manifest["reports"]:
                failures.append(name)

    return {
        "evidence": "incomplete" if failures else "passed",
        **candidate,
        "image_digest": image_digest,
        "previous_image_digest": previous_digest,
        "baseline": baseline_identity,
        "environment": manifest["environment"] if manifest is not None else None,
        "scope": {"require_live": live, "require_trino": trino, "database_drivers": sorted(
            {"postgresql", *database_drivers, *({"trino"} if trino else set())}
        )},
        "failed_or_missing": list(dict.fromkeys(failures)),
        "skipped": skipped,
        "owners": owners,
        "measurements": measurements,
        "load_limits": load_limits,
        "limits_seconds": {"rehearsal": recovery_limit, "snapshot_age": age_limit},
    }


def manifest_main(argv):
    parser = argparse.ArgumentParser(description="Bind collected report bytes to a release or baseline identity.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--image-id", required=True)
    parser.add_argument("--image-digest", help="Registry manifest digest for candidate evidence")
    parser.add_argument("--environment", required=True, help="Opaque ID of the agreed load environment and settings")
    parser.add_argument("--baseline", action="store_true", help="Bind only the baseline mixed-load report")
    args = parser.parse_args(argv)
    if not args.baseline and not IMAGE.fullmatch(args.image_digest or ""):
        parser.error("Candidate evidence requires a sha256 registry manifest digest")
    try:
        source = identity(args.commit, args.image_id)
        if not token(args.environment):
            raise ValueError("Expected a nonempty environment identifier")
        filenames = ("mixed-load.json",) if args.baseline else REPORTS
        reports = {}
        for filename in filenames:
            try:
                reports[filename] = hashlib.sha256(read_file(args.folder / filename)).hexdigest()
            except FileNotFoundError:
                if args.baseline:
                    raise
    except (OSError, ValueError):
        parser.error("Could not bind the evidence. Check identifiers and report files.")
    print(json.dumps({
        "schema_version": 1,
        "role": "baseline" if args.baseline else "candidate",
        **source,
        **({} if args.baseline else {"image_digest": args.image_digest}),
        "environment": args.environment,
        "reports": reports,
    }, indent=2))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "manifest":
        return manifest_main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--baseline-commit", required=True, help="Independently identified baseline commit")
    parser.add_argument("--baseline-image-id", required=True, help="Independently identified baseline local image ID")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--image-id", required=True, help="Local Docker image ID")
    parser.add_argument("--image-digest", required=True, help="Candidate registry manifest digest")
    parser.add_argument("--previous-image-digest", required=True, help="Approved rollback registry manifest digest")
    parser.add_argument("--max-rehearsal-seconds", type=int, required=True)
    parser.add_argument("--max-snapshot-age-seconds", type=int, required=True)
    parser.add_argument("--max-regression-percent", type=threshold, required=True)
    parser.add_argument("--max-flow-p95-seconds", type=threshold, required=True)
    parser.add_argument("--max-operation-p95-seconds", type=threshold, required=True)
    parser.add_argument("--require-live", action="store_true")
    parser.add_argument("--require-trino", action="store_true")
    parser.add_argument("--database-driver", action="append", default=[], type=str.lower,
                        help="Additional target database driver ID; repeat for each driver")
    args = parser.parse_args(argv)
    try:
        candidate = identity(args.commit, args.image_id)
        baseline_expected = identity(args.baseline_commit, args.baseline_image_id)
    except ValueError as exc:
        parser.error(str(exc))
    if any(not IMAGE.fullmatch(value) for value in (args.image_digest, args.previous_image_digest)):
        parser.error("Expected sha256 registry manifest digests")
    if args.image_digest == args.previous_image_digest:
        parser.error("Candidate and rollback registry manifest digests must differ")
    if min(args.max_rehearsal_seconds, args.max_snapshot_age_seconds) <= 0:
        parser.error("Recovery limits must be positive")
    if any(not token(driver) or driver == "trino" for driver in args.database_driver):
        parser.error("Expected database driver IDs. Use --require-trino for Trino.")
    load_limits = {
        "max_regression_percent": args.max_regression_percent,
        "max_flow_p95_seconds": args.max_flow_p95_seconds,
        "max_operation_p95_seconds": args.max_operation_p95_seconds,
    }
    report = check(
        args.folder, args.baseline, baseline_expected, candidate, args.image_digest, args.previous_image_digest,
        args.max_rehearsal_seconds, args.max_snapshot_age_seconds, load_limits, args.require_live,
        args.require_trino, args.database_driver,
    )
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(bool(report["failed_or_missing"]))


if __name__ == "__main__":
    sys.exit(main())
