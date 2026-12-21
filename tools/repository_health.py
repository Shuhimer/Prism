"""Read-only GitHub release history and Dependabot triage. Requires authenticated gh."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import re
import subprocess
import sys

GATE = "Prism merge gate"
MAIN = "main"
EXPECTED = {
    GATE,
    "changes",
    "checks",
    "frontend",
    "backend (polars)",
    "backend (duckdb)",
    "cluster",
    "browser (workspace)",
    "browser (reports)",
    "security-audit / node",
    "security-audit / python",
}


def duration(job):
    if job.get("started_at") and job.get("completed_at"):
        return int(
            (
                datetime.fromisoformat(job["completed_at"])
                - datetime.fromisoformat(job["started_at"])
            ).total_seconds()
        )


def evaluate(runs, sha):
    """Newest first. Never count dispatches, retries of one run or stale revisions as nights."""
    relevant = [
        r for r in runs if r["head_sha"] == sha and r["event"] in ("push", "schedule")
    ]
    pushes = [r for r in relevant if r["event"] == "push"]
    push = pushes[0] if pushes else None
    nights = [
        r
        for r in relevant
        if r["event"] == "schedule" and push and r["created_at"] > push["created_at"]
    ]
    streak = 0
    seen = set()
    for run in nights:
        if not run["passed"]:
            break
        day = run["created_at"][:10]
        if (
            seen
            and day not in seen
            and (datetime.fromisoformat(min(seen)) - datetime.fromisoformat(day)).days
            != 1
        ):
            break
        if day not in seen:
            streak += 1
            seen.add(day)
    return {
        "push_passed": bool(push and push["passed"]),
        "green_nights": streak,
        "phase_zero_passed": bool(push and push["passed"] and streak >= 2),
    }


def rollup(runs):
    counts = defaultdict(Counter)
    outcomes = defaultdict(set)
    for run in runs:
        for job in run["jobs"]:
            name, result = job["name"], job["conclusion"]
            counts[name][result] += 1
            outcomes[(run["head_sha"], name)].add(result)
            seconds = duration(job)
            if seconds is not None:
                counts[name]["max_seconds"] = max(counts[name]["max_seconds"], seconds)
    unstable = sorted(
        {
            name
            for (_, name), states in outcomes.items()
            if "success" in states
            and states.intersection({"failure", "cancelled", "timed_out"})
        }
    )
    return {"jobs": dict(counts), "mixed_results_same_commit": unstable}


def triage(pr, sha):
    if pr["author"]["login"] not in ("app/dependabot", "dependabot[bot]"):
        return None
    title = pr["title"].lower()
    branch = pr["headRefName"]
    checks = [c for c in pr["statusCheckRollup"] if c.get("name") == GATE]
    passed = len(checks) == 1 and checks[0].get("conclusion") == "SUCCESS"
    if "lucide-react" in title or (
        branch.startswith("dependabot/docker/") and "python" in title
    ):
        status = "hold-runtime-or-icons"
    elif not passed:
        status = "resolve-checks"
    elif pr["baseRefOid"] != sha or pr["mergeStateStatus"] != "CLEAN" or pr["isDraft"]:
        status = "update-or-review"
    elif branch.startswith("dependabot/github_actions/"):
        status = "review-runner-compatibility"
    elif branch.startswith("dependabot/pip/"):
        status = "verify-runtime-lock"
    else:
        status = "review-diff"
    return {"number": pr["number"], "gate_passed": passed, "action": status}


def gh(*args):
    return json.loads(subprocess.check_output(["gh", *args], text=True, timeout=45))


def inspect(repo, limit):
    def api(path):
        return gh("api", f"repos/{repo}{path}")

    branch = api("/branches/main")
    sha = branch["commit"]["sha"]
    runs = []
    recent = api("/actions/workflows/ci.yml/runs?branch=main&per_page=50")[
        "workflow_runs"
    ]
    for item in recent:
        if item["event"] not in ("push", "schedule") or item["head_branch"] != MAIN:
            continue
        jobs = api(f"/actions/runs/{item['id']}/jobs?per_page=100")["jobs"]
        passed = {j["name"] for j in jobs if j["conclusion"] == "success"}
        runs.append(
            {
                k: item[k]
                for k in ("id", "event", "head_sha", "created_at", "conclusion")
            }
        )
        runs[-1].update(
            jobs=jobs, passed=item["conclusion"] == "success" and EXPECTED <= passed
        )
        if len(runs) >= limit:
            break
    pulls = gh(
        "pr",
        "list",
        "-R",
        repo,
        "--base",
        MAIN,
        "--limit",
        "100",
        "--json",
        "author,number,headRefName,headRefOid,title,statusCheckRollup,mergeStateStatus,isDraft",
    )
    for pr in pulls:
        if pr["author"]["login"] in ("app/dependabot", "dependabot[bot]"):
            comparison = api(f"/compare/{sha}...{pr['headRefOid']}?per_page=1")
            pr["baseRefOid"] = comparison["merge_base_commit"]["sha"]
    result = {
        "revision": sha,
        "protected": branch["protected"],
        "delete_on_merge": api("")["delete_branch_on_merge"],
        "rulesets": len(api("/rulesets")),
        **evaluate(runs, sha),
        **rollup(runs),
        "runs": [{k: v for k, v in r.items() if k != "jobs"} for r in runs],
        "dependabot": [entry for pr in pulls if (entry := triage(pr, sha))],
    }
    if api("/branches/main")["commit"]["sha"] != sha:
        raise RuntimeError("main changed during inspection. Repeat the check.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--require-stable", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo) or not 3 <= args.limit <= 30:
        parser.error("Supply OWNER/REPO and a history limit between 3 and 30")
    result = inspect(args.repo, args.limit)
    print(json.dumps(result, indent=2))
    return int(args.require_stable and not result["phase_zero_passed"])


if __name__ == "__main__":
    sys.exit(main())
