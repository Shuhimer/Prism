"""Read-only main policy snapshot, restoration comparison and activation checks."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from ci_scope import scope

POLICY = Path(__file__).resolve().parents[1] / ".github/main-ruleset.json"


def api(repo, endpoint):
    command = ["gh", "api", f"repos/{repo}{endpoint}"]
    result = subprocess.run(command, text=True, capture_output=True, timeout=45)
    if result.returncode:
        # An integration without administration read access must never certify an empty policy.
        if endpoint == "/branches/main/protection" and "HTTP 404" in result.stderr:
            if (
                json.loads(result.stdout or "{}").get("message")
                == "Branch not protected"
            ):
                return None
        raise RuntimeError(
            f"Cannot read {endpoint or 'repository'} with current GitHub credentials"
        )
    return json.loads(result.stdout)


def snapshot(repo, get=api):
    info = get(repo, "")
    if info["default_branch"] != "main":
        raise ValueError("Expected main as the default branch")
    classic = get(repo, "/branches/main/protection")
    rulesets = []
    page = 1
    while True:
        listed = get(repo, f"/rulesets?includes_parents=true&per_page=100&page={page}")
        for entry in listed:
            detail = get(repo, f"/rulesets/{entry['id']}?includes_parents=true")
            if "bypass_actors" not in detail:
                raise ValueError(
                    "Incomplete ruleset visibility. Obtain repository administration read access."
                )
            rulesets.append(
                {
                    key: detail[key]
                    for key in (
                        "name",
                        "target",
                        "source",
                        "source_type",
                        "enforcement",
                        "bypass_actors",
                        "conditions",
                        "rules",
                    )
                }
            )
        if len(listed) < 100:
            break
        page += 1
    return {
        "repo": info["full_name"],
        "repository_id": info["id"],
        "delete_on_merge": info["delete_branch_on_merge"],
        "classic": classic,
        "rulesets": sorted(rulesets, key=lambda item: (item["source"], item["name"])),
    }


def active(state):
    policy = json.loads(POLICY.read_text())
    for item in state["rulesets"]:
        if item["source"] != state["repo"] or any(
            item[key] != policy[key]
            for key in ("target", "name", "conditions", "enforcement", "bypass_actors")
        ):
            continue
        rules = {rule["type"]: rule.get("parameters", {}) for rule in item["rules"]}
        if all(
            rule["type"] in rules
            and all(
                rules[rule["type"]].get(key) == value
                for key, value in rule.get("parameters", {}).items()
                if key != "required_approving_review_count"
            )
            for rule in policy["rules"]
        ):
            return state["delete_on_merge"] is True
    return False


def verify_run(repo, run_id, case, sha, get=api):
    run = get(repo, f"/actions/runs/{run_id}")
    expected = "failure" if case == "negative" else "success"
    prs = run["pull_requests"]
    if (
        run["event"] != "pull_request"
        or run["path"] != ".github/workflows/ci.yml"
        or run["conclusion"] != expected
        or len(prs) != 1
        or prs[0]["base"]["ref"] != "main"
        or prs[0]["base"]["sha"] != sha
        or prs[0]["head"]["sha"] != run["head_sha"]
    ):
        raise ValueError(f"Invalid or outdated {case} proof")
    number = prs[0]["number"]
    pr = get(repo, f"/pulls/{number}")
    if pr["head"]["sha"] != run["head_sha"] or pr["merged"]:
        raise ValueError("Proof must be from the current unmerged PR head")
    files = get(repo, f"/pulls/{number}/files?per_page=100")
    if not files or pr["changed_files"] != len(files):
        raise ValueError("Use small proof PRs with at most 100 files")
    paths = {
        item[key]
        for item in files
        for key in ("filename", "previous_filename")
        if key in item
    }
    if (
        ".github/workflows/ci.yml" in paths
        or "tools/ci_gate.sh" in paths
        or "tools/ci_scope.py" in paths
    ):
        raise ValueError("Proof cannot change the gate")
    code, _, audit = scope(paths)
    if (case == "docs" and code) or (case == "dependency" and not audit):
        raise ValueError("Unexpected proof scope")
    result = get(repo, f"/actions/runs/{run_id}/jobs?per_page=100")
    jobs = {job["name"]: job["conclusion"] for job in result["jobs"]}
    if len(jobs) != result["total_count"] or jobs.get("Prism merge gate") != expected:
        raise ValueError(f"Missing or ambiguous {case} merge gate")
    tests = ("frontend", "backend (polars)", "backend (duckdb)")
    if case == "negative":
        if not all(
            path.startswith(("frontend/tests/", "backend/tests/")) for path in paths
        ):
            raise ValueError("Use a test-only PR for the negative proof")
        if not any(
            job["name"] in tests
            and job["conclusion"] == "failure"
            and any(
                step["name"] in ("Test API", "Frontend module tests")
                and step["conclusion"] == "failure"
                for step in job["steps"]
            )
            for job in result["jobs"]
        ):
            raise ValueError("Expected a failed test job")
    elif case == "dependency":
        if not all(
            jobs.get(name) == "success"
            for name in (*tests, "security-audit / node", "security-audit / python")
        ):
            raise ValueError("Missing product or dependency checks")
    else:
        # GitHub can skip a matrix before expanding it.
        backend = ("backend",) if "backend" in jobs else tests[1:]
        if not all(
            jobs.get(name) == "skipped" for name in ("frontend", *backend, "cluster")
        ):
            raise ValueError("Expected documentation-only skips")
    return number


def verify_prs(repo, run_ids):
    sha = api(repo, "/branches/main")["commit"]["sha"]
    numbers = {
        verify_run(repo, run_id, case, sha)
        for case, run_id in zip(
            ("docs", "dependency", "negative"), run_ids, strict=True
        )
    }
    if len(numbers) != 3 or api(repo, "/branches/main")["commit"]["sha"] != sha:
        raise ValueError("Expected three distinct PRs on unchanged main")
    print(f"Verified three gate outcomes on {sha}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--verify-pr-runs",
        type=int,
        nargs=3,
        metavar=("DOCS", "DEPENDENCY", "NEGATIVE"),
    )
    mode.add_argument("--snapshot", type=Path)
    mode.add_argument("--verify-restored", type=Path)
    mode.add_argument("--verify-active", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error("Expected OWNER/REPO")
    try:
        if args.verify_pr_runs:
            return verify_prs(args.repo, args.verify_pr_runs)
        state = snapshot(args.repo)
        if args.snapshot:
            fd = os.open(args.snapshot, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as output:
                json.dump(state, output, indent=2)
            print(
                "Snapshot recorded. Retain it privately with the administrator export."
            )
        elif args.verify_restored:
            if state != json.loads(args.verify_restored.read_text()):
                parser.error("Live policy differs from the recorded snapshot")
            print("Live policy matches the snapshot")
        elif not active(state):
            parser.error("Expected active main rules and automatic branch deletion")
        else:
            print("Main rules and automatic branch deletion verified")
    except (
        ValueError,
        OSError,
        RuntimeError,
        KeyError,
        subprocess.TimeoutExpired,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
