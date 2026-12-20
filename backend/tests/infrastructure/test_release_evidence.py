"""A stale image, unverified restore, or partial agent trial blocks acceptance."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
REVISION = "a" * 40
IMAGE = "sha256:" + "b" * 64


@pytest.fixture()
def bundle(tmp_path):
    reports = {
        "image-smoke": dict(
            commit=REVISION,
            image_id=IMAGE,
            nonroot_readonly_api_worker_dispatcher="passed",
            demo_rows=240,
            chart_source_rows=240,
            signed_model_and_inference_rows=240,
            wide_ingest_columns=1001,
            image="private-registry",
        ),
        "workspace": dict(cold_ready_ms=[1000] * 30, upload_profile_GETs=1),
        "recovery": dict(
            action="rehearse",
            status="passed",
            result={"status": "passed"},
            snapshot_age_seconds=120,
            elapsed_seconds=20,
        ),
        "agent": {
            "mode": "self-test",
            "total": 8,
            "passed": 8,
            "results": [
                dict(trial=i, case=name, passed=True)
                for i in (1, 2)
                for name in (
                    "filtered_chart",
                    "clarification",
                    "apply_chart",
                    "analysis_result",
                )
            ],
        },
    }
    operations = ["grid", "charts", "dashboard_filter", "statistics"]
    reports["mixed-load"] = dict(
        schema_version=1,
        workspaces=3,
        rows_per_dataset=120,
        rounds=3,
        rounds_completed=3,
        queue_drained=True,
        cancelled_lease_released=True,
        worker_supervisors_running=True,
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
    for key, data in reports.items():
        (tmp_path / (key + ".json")).write_text(json.dumps(data))
    return tmp_path


def run(folder, *options):
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/release_evidence.py"),
            str(folder),
            "--commit",
            REVISION,
            "--image-id",
            IMAGE,
            "--max-rehearsal-seconds",
            "30",
            "--max-snapshot-age-seconds",
            "180",
            *options,
        ],
        capture_output=True,
        text=True,
    )
    assert "private-registry" not in proc.stdout
    return proc.returncode, json.loads(proc.stdout)


def test_checks(bundle):
    code, report = run(bundle)
    assert code == 0 and report["skipped"] == ["provider"]
    assert run(bundle, "--require-live")[0] == 1
    (bundle / "provider.json").write_bytes((bundle / "agent.json").read_bytes())
    assert run(bundle, "--require-live")[1]["failed_or_missing"] == ["provider"]


@pytest.mark.parametrize(
    "name,key,value",
    [
        ("image-smoke", "image_id", "sha256:" + "c" * 64),
        ("image-smoke", "commit", "d" * 40),
        ("recovery", "elapsed_seconds", 31),
        ("recovery", "snapshot_age_seconds", 181),
        ("recovery", "action", "verify"),
        ("recovery", "result", {"status": "failed"}),
        ("benchmark-polars", "execution_engine", "duckdb"),
        ("benchmark-duckdb", "peak_rss_mib", 2048),
        ("workspace", "cold_ready_ms", [3001] * 30),
        ("workspace", "cold_ready_ms", [0] * 29),
        ("agent", "results", []),
        ("agent", "passed", 7),
        ("mixed-load", "rounds_completed", 2),
    ],
)
def test_reject_invalid_report(bundle, name, key, value):
    path = bundle / (name + ".json")
    path.write_text(json.dumps({**json.loads(path.read_text()), key: value}))
    code, report = run(bundle)
    assert code == 1 and report["failed_or_missing"] == [name]


def test_smoke_artifact_allowlist(bundle, monkeypatch):
    state = bundle / ".cluster-local"
    state.mkdir()
    (bundle / "image-smoke.json").rename(state / "image-smoke.json")
    monkeypatch.setenv("GITHUB_SHA", REVISION)
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/collect_cluster_artifacts.py"),
            "--output",
            "out",
        ],
        cwd=bundle,
        check=True,
    )
    record = json.loads((bundle / "out/image-smoke.json").read_text())
    assert record["image_id"] == IMAGE and "image" not in record
