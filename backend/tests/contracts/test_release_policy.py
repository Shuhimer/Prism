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
