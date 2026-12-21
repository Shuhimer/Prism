"""Exercise release decisions against complete, altered and incomplete evidence."""

import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "tools/release_evidence.py"
REVISION, BASE_REVISION = "a" * 40, "b" * 40
IMAGE, BASE_IMAGE, DIGEST, PREVIOUS = ("sha256:" + char * 64 for char in "cdef")
CASES = ("filtered_chart", "clarification", "apply_chart", "analysis_result", "visible_analysis")
OPERATIONS_CHECKS = (
    "dependency-audits", "previous-release-migration", "cross-replica-tracing",
    "restored-application", "rollback", "access", "visual-review", "database-postgresql",
)
CLUSTER_CASES = (
    ("test_migration_upgrade", "test_v1_upgrade_is_repeatable_and_preserves_boards"),
    ("test_cluster", "test_worker_death_recovers_without_duplicate_dataset"),
    ("test_cluster", "test_broker_outage_keeps_accepted_job"),
    ("test_cache_scheduling", "test_request_trace_survives_dispatch_and_worker_retry"),
    ("test_accounts_cluster", "test_accounts_cross_pod_permissions_and_suspended_jobs"),
    ("test_mcp_quota", "test_mcp_quota_is_atomic_and_isolated_across_replicas"),
)


def save(folder, name, report):
    (folder / f"{name}.json").write_text(json.dumps(report), encoding="utf-8")


def change(folder, name, **changes):
    path = folder / f"{name}.json"
    save(folder, name, {**json.loads(path.read_text(encoding="utf-8")), **changes})


def write_junit(path, cases, *, module="cluster", failed_case=None, outcome="skipped"):
    suite = ElementTree.Element("testsuite")
    for file, test in cases:
        case = ElementTree.SubElement(
            suite, "testcase", classname=f"tests.{module}.{file}", name=test
        )
        if test == failed_case:
            ElementTree.SubElement(case, outcome)
    ElementTree.ElementTree(suite).write(path, encoding="utf-8")


def agent_report(mode, rounds):
    results = [
        dict(trial=trial, case=name, passed=True, checks={"verified": True}, model_calls=1)
        for trial in range(1, rounds + 1)
        for name in CASES
    ]
    return {"mode": mode, "total": len(results), "passed": len(results), "results": results}


def manifest(folder, *, baseline=False, environment="dedicated-host"):
    command = [
        sys.executable, str(TOOL), "manifest", str(folder), "--environment", environment,
        "--commit", BASE_REVISION if baseline else REVISION,
        "--image-id", BASE_IMAGE if baseline else IMAGE,
    ]
    command += ["--baseline"] if baseline else ["--image-digest", DIGEST]
    result = subprocess.run(command, check=True, capture_output=True)
    (folder / "manifest.json").write_bytes(result.stdout)


@pytest.fixture()
def bundle(tmp_path):
    folder, baseline = tmp_path / "candidate", tmp_path / "baseline"
    folder.mkdir()
    baseline.mkdir()
    reports = {
        "image-smoke": dict(
            commit=REVISION, image_id=IMAGE, nonroot_readonly_api_worker_dispatcher="passed",
            demo_rows=240, chart_source_rows=240, signed_model_and_inference_rows=240,
            wide_ingest_columns=1001, image="private-registry",
        ),
        "workspace": dict(
            cold_ready_ms=[1000] * 30, upload_profile_GETs=1,
            assets=[dict(name="/assets/index.js", transferred=1000, decoded=2000)],
        ),
        "recovery": dict(
            action="rehearse", status="passed", target_may_be_partial=False,
            result={"status": "passed", "checks": [
                dict(check="restored_object_checksums", status="passed", checked=1, failed=0),
                dict(check="database_inventory", status="passed", tables=1, mismatched_tables=0),
                dict(check="access_grants", status="passed", tables=1, mismatched_tables=0),
                dict(check="database_object_references", status="passed", references=1, missing=0),
                dict(check="object_descriptor_bindings", status="passed", checked=1, failed=0),
                dict(check="migration_readiness", status="passed", missing_migrations=0),
                dict(check="asset_references", status="passed", checked_dataset_references=1, missing=0),
                dict(check="model_signatures", status="passed", checked=1, failed=0),
                dict(check="prism_ai_models_key", status="passed", checked=1, failed=0),
                dict(check="prism_connections_key", status="passed", checked=1, failed=0),
                dict(check="prism_smtp_key", status="not_applicable", checked=0, failed=0),
            ]},
            snapshot_age_seconds=120,
            elapsed_seconds=20,
        ),
        "agent": agent_report("self-test", 2),
    }
    operations = ["grid", "charts", "dashboard_filter", "statistics"]
    reports["mixed-load"] = dict(
        schema_version=1, workspaces=3, rows_per_dataset=120, rounds=3, rounds_completed=3,
        queue_drained=True, cancelled_lease_released=True, worker_supervisors_running=True,
        waves=[
            dict(
                concurrent_users=n,
                user_flows=dict(requests=3 * n, successes=3 * n, p95_seconds=2.1),
                operation_sample_counts=dict.fromkeys(operations, 3 * n),
                operation_p95_seconds=dict.fromkeys(operations, 1.3),
            )
            for n in (1, 4, 16)
        ],
    )
    for engine in ("polars", "duckdb"):
        reports["benchmark-" + engine] = dict(
            execution_engine=engine, passed=True, rows=100000001, peak_rss_mib=800
        )
    checks = {
        name: dict(status="passed", owner="owner", evidence_ref="private-check-reference")
        for name in (*OPERATIONS_CHECKS, "trino", "provider")
    }
    checks["previous-release-migration"].update(previous_image_digest=PREVIOUS)
    checks["rollback"].update(method="image-rollback", previous_image_digest=PREVIOUS)
    for name in ("trino", "provider"):
        checks[name].update(status="skipped", reason="outside-release-scope")
    reports["operations"] = {
        "owners": {role: f"{role}-owner" for role in ("release", "qa", "operations", "rollback")},
        "checks": checks,
    }
    for name, report in reports.items():
        save(folder, name, report)
    write_junit(folder / "cluster.xml", CLUSTER_CASES)
    save(baseline, "mixed-load", reports["mixed-load"])
    manifest(folder)
    manifest(baseline, baseline=True)
    return folder, baseline


def run(bundle, *options):
    folder, baseline = bundle
    proc = subprocess.run(
        [
            sys.executable, str(TOOL), str(folder), "--baseline", str(baseline),
            "--baseline-commit", BASE_REVISION, "--baseline-image-id", BASE_IMAGE,
            "--commit", REVISION, "--image-id", IMAGE, "--image-digest", DIGEST,
            "--previous-image-digest", PREVIOUS,
            "--max-rehearsal-seconds", "30", "--max-snapshot-age-seconds", "180",
            "--max-regression-percent", "20",
            "--max-flow-p95-seconds", "3", "--max-operation-p95-seconds", "3",
            *options,
        ],
        capture_output=True, text=True,
    )
    assert "private-registry" not in proc.stdout
    assert "private-check-reference" not in proc.stdout
    assert not proc.stderr, proc.stderr
    return proc.returncode, json.loads(proc.stdout)


def test_passes_with_matching_baseline_and_owned_skips(bundle):
    code, report = run(bundle)
    assert code == 0 and report["evidence"] == "passed"
    assert report["baseline"] == {"commit": BASE_REVISION, "image_id": BASE_IMAGE}
    assert report["owners"]["rollback"] == "rollback-owner"
    assert report["skipped"] == [
        {"check": name, "owner": "owner", "reason": "outside-release-scope"}
        for name in ("provider", "trino")
    ]
    assert len(report["measurements"]["load_comparison"]["measurements"]) == 15


def test_required_live_and_trino_need_real_cases(bundle):
    folder, _ = bundle
    options = ("--require-live", "--require-trino")
    assert set(run(bundle, *options)[1]["failed_or_missing"]) == {"provider", "trino"}
    operations = json.loads((folder / "operations.json").read_text())
    for name in ("provider", "trino"):
        operations["checks"][name]["status"] = "passed"
    save(folder, "operations", operations)
    save(folder, "provider", agent_report("self-test", 1))
    trino_cases = (("test_sql", "test_sql_database_roundtrip[trino]"),)
    write_junit(folder / "trino.xml", trino_cases, module="local_services", failed_case=trino_cases[0][1])
    manifest(folder)
    assert run(bundle, *options)[1]["failed_or_missing"] == ["provider", "trino"]

    save(folder, "provider", agent_report("live", 1))
    write_junit(folder / "trino.xml", trino_cases, module="local_services")
    manifest(folder)
    assert run(bundle, *options)[0] == 0


@pytest.mark.parametrize(
    "name,key,value",
    [
        ("image-smoke", "image_id", PREVIOUS),
        ("image-smoke", "commit", BASE_REVISION),
        ("recovery", "elapsed_seconds", 31),
        ("recovery", "snapshot_age_seconds", 181),
        ("recovery", "action", "verify"),
        ("recovery", "result", {"status": "passed", "checks": []}),
        ("recovery", "result", {"status": "failed"}),
        ("recovery", "target_may_be_partial", True),
        ("benchmark-polars", "execution_engine", "duckdb"),
        ("benchmark-duckdb", "peak_rss_mib", 2048),
        ("workspace", "cold_ready_ms", [3001] * 30),
        ("workspace", "cold_ready_ms", [0] * 29),
        ("workspace", "upload_profile_GETs", True),
        ("agent", "results", []),
        ("agent", "passed", 7),
        ("mixed-load", "rounds_completed", 2),
        ("operations", "owners", {"release": "owner"}),
        ("operations", "checks", {}),
    ],
)
def test_semantically_invalid_bound_report_blocks_release(bundle, name, key, value):
    folder, _ = bundle
    change(folder, name, **{key: value})
    manifest(folder)
    code, report = run(bundle)
    assert code == 1 and report["failed_or_missing"] == [name]


def test_candidate_files_cannot_be_replaced_after_binding(bundle):
    folder, _ = bundle
    change(folder, "workspace", cold_ready_ms=[1001] * 30)
    assert run(bundle)[1]["failed_or_missing"] == ["workspace"]
    change(folder, "manifest", image_id=BASE_IMAGE)
    assert run(bundle)[1]["failed_or_missing"] == ["candidate-manifest"]


def test_baseline_requires_matching_environment_and_bound_report(bundle):
    _, baseline = bundle
    change(baseline, "mixed-load", note="bytes changed without rebinding")
    assert run(bundle)[1]["failed_or_missing"] == ["baseline"]
    manifest(baseline, baseline=True, environment="other-host")
    assert run(bundle)[1]["failed_or_missing"] == ["baseline"]


def test_regression_and_absolute_ceiling_block_release(bundle):
    folder, baseline = bundle
    workload = json.loads((folder / "mixed-load.json").read_text())
    workload["waves"][2]["user_flows"]["p95_seconds"] = 3.1
    save(folder, "mixed-load", workload)
    manifest(folder)
    code, report = run(bundle)
    assert code == 1 and report["failed_or_missing"] == ["load-regression"]
    failures = [
        row for row in report["measurements"]["load_comparison"]["measurements"] if row["exceeded_thresholds"]
    ]
    assert failures[0]["exceeded_thresholds"] == ["max_regression_percent", "max_flow_p95_seconds"]
    change(baseline, "mixed-load", workspaces=4)
    manifest(baseline, baseline=True)
    assert run(bundle)[1]["failed_or_missing"] == ["load-regression"]


def test_skipped_cluster_tests_block_release(bundle):
    folder, _ = bundle
    write_junit(folder / "cluster.xml", CLUSTER_CASES, failed_case=CLUSTER_CASES[3][1])
    manifest(folder)
    assert run(bundle)[1]["failed_or_missing"] == ["tracing"]


def test_manual_denials_and_missing_driver_checks_block_release(bundle):
    folder, _ = bundle
    operations = json.loads((folder / "operations.json").read_text())
    operations["checks"]["access"]["status"] = "failed"
    save(folder, "operations", operations)
    manifest(folder)
    assert run(bundle)[1]["failed_or_missing"] == ["access"]
    assert run(bundle, "--database-driver", "mysql")[1]["failed_or_missing"] == ["operations"]


def test_smoke_artifact_allowlist(bundle, tmp_path, monkeypatch):
    folder, _ = bundle
    state = tmp_path / ".cluster-local"
    state.mkdir()
    (state / "image-smoke.json").write_bytes((folder / "image-smoke.json").read_bytes())
    monkeypatch.setenv("GITHUB_SHA", REVISION)
    subprocess.run(
        [sys.executable, str(ROOT / "tools/collect_cluster_artifacts.py"), "--output", "out"],
        cwd=tmp_path, check=True,
    )
    record = json.loads((tmp_path / "out/image-smoke.json").read_text())
    assert record["image_id"] == IMAGE and "image" not in record


def test_baseline_identity_must_match_independent_selection(bundle):
    _, baseline = bundle
    data = json.loads((baseline / "manifest.json").read_text())
    data["commit"] = "1" * 40
    (baseline / "manifest.json").write_text(json.dumps(data))
    assert "baseline" in run(bundle)[1]["failed_or_missing"]
    data["commit"] = BASE_REVISION
    data["image_id"] = "sha256:" + "2" * 64
    (baseline / "manifest.json").write_text(json.dumps(data))
    assert "baseline" in run(bundle)[1]["failed_or_missing"]


@pytest.mark.parametrize("check_name", ["previous-release-migration", "rollback"])
def test_previous_release_checks_must_match_approved_digest(bundle, check_name):
    folder, _ = bundle
    path = folder / "operations.json"
    data = json.loads(path.read_text())
    data["checks"][check_name]["previous_image_digest"] = DIGEST
    path.write_text(json.dumps(data))
    manifest(folder)
    assert "operations" in run(bundle)[1]["failed_or_missing"]
