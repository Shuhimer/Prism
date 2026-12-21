"""Keep repository policy and the check exposed by Actions in sync."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[3]


def test_protection_requires_pr_and_exact_gate():
    policy = json.loads((ROOT / ".github/main-ruleset.json").read_text())
    assert policy["conditions"]["ref_name"] == {"include": ["refs/heads/main"], "exclude": []}
    assert policy["enforcement"] == "active" and policy["bypass_actors"] == []
    rules = {rule["type"]: rule for rule in policy["rules"]}
    assert {"pull_request", "deletion", "non_fast_forward"} <= rules.keys()
    checks = rules["required_status_checks"]["parameters"]
    assert checks["strict_required_status_checks_policy"] is True
    assert checks["required_status_checks"] == [
        {"context": "Prism merge gate", "integration_id": 15368}
    ]
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "    name: Prism merge gate\n" in workflow


@pytest.mark.skipif(not shutil.which("helm"), reason="Helm is installed in the cluster job")
def test_release_uses_one_app_digest():
    digest = "sha256:" + "a" * 64
    cmd = ["helm", "template", "check", "deploy/helm/prism",
           "--set-string", "image.repository=registry.invalid/team/prism", "--set-string"]
    result = subprocess.check_output([*cmd, "image.digest=" + digest], cwd=ROOT, text=True)
    images = [line.strip() for line in result.splitlines() if line.strip().startswith("image:")]
    assert len(images) >= 4
    assert set(images) == {"image: registry.invalid/team/prism@" + digest}
    bad = subprocess.run([*cmd, "image.digest=invalid"], cwd=ROOT, capture_output=True, text=True)
    assert bad.returncode != 0 and "image.digest" in bad.stderr


@pytest.mark.skipif(not shutil.which("helm"), reason="Helm is installed in the cluster job")
def test_existing_tag_only_helm_values():
    result = subprocess.check_output(
        ["helm", "template", "check", "deploy/helm/prism", "--set", "image.digest=null",
         "--set-string", "image.tag=existing-release"],
        cwd=ROOT, text=True,
    )
    assert "image: ghcr.io/shuhimer/data-viz-service:existing-release" in result


def test_admin_policy_snapshot_and_verification(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import main_controls as controls

    policy = json.loads(controls.POLICY.read_text())
    policy.update(source="team/project", source_type="Repository")
    info = dict(default_branch="main", full_name="team/project", id=8, delete_branch_on_merge=True)
    responses = {
        "": info,
        "/branches/main/protection": None,
        "/rulesets?includes_parents=true&per_page=100&page=1": [{"id": 7}],
        "/rulesets/7?includes_parents=true": policy,
    }
    def read():
        return controls.snapshot("team/project", lambda repo, path: responses[path])
    assert controls.active(read())
    assert not controls.active(read() | {"delete_on_merge": False})
    policy["bypass_actors"] = [{"actor_id": 1}]
    assert not controls.active(read())
    policy["bypass_actors"] = []
    policy["rules"][-1]["parameters"]["required_status_checks"][0]["integration_id"] = 1
    assert not controls.active(read())
    del policy["bypass_actors"]
    with pytest.raises(ValueError, match="visibility"):
        read()


def test_admin_protection_denial_is_not_empty(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import main_controls as controls

    result = subprocess.CompletedProcess([], 1, '{"message":"Branch not protected"}', "HTTP 403")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: result)
    with pytest.raises(RuntimeError, match="credentials"):
        controls.api("team/project", "/branches/main/protection")
    result.stderr = "HTTP 404"
    assert controls.api("team/project", "/branches/main/protection") is None


@pytest.mark.parametrize("case", ["docs", "dependency", "negative"])
def test_gate_proof_requires_current_pr_and_correct_outcome(monkeypatch, case):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import main_controls as controls

    head = {"sha": "topic"}
    pr = {"number": 23, "head": head, "base": {"ref": "main", "sha": "current"}}
    outcome = "failure" if case == "negative" else "success"
    run = dict(event="pull_request", path=".github/workflows/ci.yml", conclusion=outcome,
               pull_requests=[pr], head_sha="topic")
    jobs = [{"name": "Prism merge gate", "conclusion": outcome}]
    for name in ("frontend", "backend (polars)", "backend (duckdb)", "cluster",
                 "security-audit / node", "security-audit / python"):
        jobs.append({"name": name, "conclusion": "skipped" if case == "docs" else outcome})
    for job in jobs:
        job["steps"] = [{"name": "Test API", "conclusion": outcome}]
    path = {"docs": "README.md", "dependency": "frontend/package-lock.json",
            "negative": "backend/tests/unit/test_failure.py"}[case]
    data = {
        "/pulls/23/files?per_page=100": [{"filename": path}],
        "/actions/runs/40": run,
        "/pulls/23": {"head": head, "merged": False, "changed_files": 1},
        "/actions/runs/40/jobs?per_page=100": {"jobs": jobs, "total_count": len(jobs)},
    }

    def verify(sha="current"):
        return controls.verify_run("team/project", 40, case, sha, lambda repo, path: data[path])

    assert verify() == 23
    with pytest.raises(ValueError):
        verify("stale")
    for job in jobs[1:]:
        job["conclusion"] = "cancelled"
    with pytest.raises(ValueError):
        verify()
