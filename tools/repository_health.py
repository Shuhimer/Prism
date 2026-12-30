"""Read-only GitHub release history and Dependabot triage. Requires authenticated gh."""

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
import json
import re
import subprocess
import sys
from urllib.parse import urlencode

GATE = "Prism merge gate"
MAIN = "main"
PAGE_SIZE = 100
FAILING_NIGHTS = 2
DEPENDABOT = {"app/dependabot", "dependabot[bot]"}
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


def newest_first(runs):
    return sorted(
        runs,
        key=lambda run: (datetime.fromisoformat(run["created_at"]), run["id"]),
        reverse=True,
    )


def evaluate(runs, sha, passed=lambda run: run["passed"]):
    """Use the latest push and one scheduled run per consecutive UTC date."""
    relevant = newest_first(r for r in runs if r["head_sha"] == sha)
    push = next((run for run in relevant if run["event"] == "push"), None)
    push_passed = bool(push and passed(push))
    green = []
    previous_day = None
    push_time = datetime.fromisoformat(push["created_at"]) if push else None
    for run in relevant:
        created_at = datetime.fromisoformat(run["created_at"])
        if push_time is None or created_at <= push_time:
            break
        if run["event"] != "schedule":
            continue
        day = created_at.astimezone(UTC).date()
        if day == previous_day:
            continue
        if (previous_day and (previous_day - day).days != 1) or not passed(run):
            break
        green.append(run)
        previous_day = day
    stable = push_passed and len(green) >= 2
    return {
        "push_passed": push_passed,
        "green_nights": len(green),
        "phase_zero_passed": stable,
        "phase_zero_status": "stable" if stable else "collecting",
        "phase_zero_evidence": {
            "push": run_reference(push) if push else None,
            "green_nights": [run_reference(run) for run in green],
        },
    }


def failed_nights(runs):
    """Count failed scheduled dates since main last passed, across commits."""
    days = set()
    for run in newest_first(runs):
        if run["status"] != "completed":
            continue
        if run["passed"]:
            break
        if run["event"] == "schedule":
            created_at = datetime.fromisoformat(run["created_at"])
            days.add(created_at.astimezone(UTC).date())
    return len(days)


def run_reference(run):
    return {key: run[key] for key in ("id", "run_attempt", "created_at")}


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


def is_dependabot(pr):
    return (pr.get("user") or {}).get("login") in DEPENDABOT


def triage(pr, sha, checks, merge_base):
    if not is_dependabot(pr):
        return None
    title = pr["title"].lower()
    branch = pr["head"]["ref"]
    gates = [
        check
        for check in checks
        if check.get("name") == GATE
        and check.get("head_sha") == pr["head"]["sha"]
        and (check.get("app") or {}).get("slug") == "github-actions"
    ]
    passed = (
        len(gates) == 1
        and gates[0].get("status") == "completed"
        and gates[0].get("conclusion") == "success"
    )
    if "lucide-react" in title or (
        branch.startswith("dependabot/docker/") and "python" in title
    ):
        status = "hold-runtime-or-icons"
    elif not passed:
        status = "resolve-checks"
    elif (
        merge_base != sha
        or pr["base"]["sha"] != sha
        or pr.get("mergeable") is not True
        or pr.get("mergeable_state") != "clean"
        or pr.get("draft") is not False
    ):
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


def pages(api, path, key=None, **query):
    page = 1
    while True:
        response = api(path, **query, per_page=PAGE_SIZE, page=page)
        items = response[key] if key else response
        yield items
        if len(items) < PAGE_SIZE:
            return
        page += 1


def inspect(repo, limit):
    def api(path, **query):
        endpoint = f"repos/{repo}{path}"
        if query:
            endpoint += "?" + urlencode(query)
        return gh("api", endpoint)

    def run_pages(**query):
        for page in pages(
            api, "/actions/workflows/ci.yml/runs", "workflow_runs", branch=MAIN, **query
        ):
            yield [
                item
                for item in page
                if item["head_branch"] == MAIN
                and item["event"] in ("push", "schedule")
                and item["event"] == query.get("event", item["event"])
                and item["head_sha"] == query.get("head_sha", item["head_sha"])
            ]

    details = {}

    def run_details(item):
        run_id, attempt = item["id"], item["run_attempt"]
        key = (run_id, attempt)
        if key not in details:
            jobs = [
                job
                for page in pages(
                    api, f"/actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs"
                )
                for job in page
            ]
            required = defaultdict(list)
            for job in jobs:
                if job["name"] in EXPECTED:
                    required[job["name"]].append(job["conclusion"])
            details[key] = {
                k: item[k]
                for k in (
                    "id",
                    "event",
                    "head_sha",
                    "created_at",
                    "status",
                    "conclusion",
                    "run_attempt",
                )
            }
            details[key].update(
                jobs=jobs,
                passed=item["status"] == "completed"
                and item["conclusion"] == "success"
                and all(required[name] == ["success"] for name in EXPECTED),
            )
        return details[key]

    branch = api("/branches/main")
    sha = branch["commit"]["sha"]
    recent = {}
    for page in run_pages():
        recent.update((item["id"], item) for item in page)
        if len(recent) >= limit:
            break
    history = newest_first(recent.values())[:limit]
    evidence = {item["id"]: item for item in history if item["head_sha"] == sha}
    if not any(item["event"] == "push" for item in evidence.values()):
        push_page = next(
            (page for page in run_pages(head_sha=sha, event="push") if page), []
        )
        if push_page:
            push = newest_first(push_page)[0]
            evidence[push["id"]] = push
            for page in run_pages(
                head_sha=sha, event="schedule", created=f">{push['created_at']}"
            ):
                evidence.update((item["id"], item) for item in page)
    phase_zero = evaluate(
        evidence.values(), sha, lambda item: run_details(item)["passed"]
    )
    runs = [run_details(evidence.get(item["id"], item)) for item in history]

    failures = failed_nights(runs)
    if failures >= FAILING_NIGHTS:
        phase_zero["phase_zero_status"] = "failing"

    pull_numbers = {
        pr["number"]
        for page in pages(api, "/pulls", state="open", base=MAIN)
        for pr in page
        if is_dependabot(pr)
    }
    dependabot = []
    for number in sorted(pull_numbers, reverse=True):
        pr = api(f"/pulls/{number}")
        if pr["state"] != "open" or pr["base"]["ref"] != MAIN or not is_dependabot(pr):
            continue
        head = pr["head"]["sha"]
        checks = [
            check
            for page in pages(
                api,
                f"/commits/{head}/check-runs",
                "check_runs",
                check_name=GATE,
                filter="latest",
            )
            for check in page
        ]
        comparison = api(f"/compare/{sha}...{head}", per_page=1)
        dependabot.append(
            triage(pr, sha, checks, comparison["merge_base_commit"]["sha"])
        )
    result = {
        "revision": sha,
        "protected": branch["protected"],
        # The read-only Actions token can omit administrator-only metadata.
        "delete_on_merge": api("").get("delete_branch_on_merge"),
        "rulesets": sum(len(page) for page in pages(api, "/rulesets")),
        **phase_zero,
        "failed_nights": failures,
        **rollup(runs),
        "runs": [{k: v for k, v in r.items() if k != "jobs"} for r in runs],
        "dependabot": dependabot,
    }
    if api("/branches/main")["commit"]["sha"] != sha:
        raise RuntimeError("main changed during inspection. Repeat the check.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument(
        "--limit", type=int, default=10, help="Recent runs to show and summarize."
    )
    parser.add_argument(
        "--require-stable",
        action="store_true",
        help="Exit 1 while collecting phase zero evidence.",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo) or not 3 <= args.limit <= 30:
        parser.error("Supply OWNER/REPO and a history limit between 3 and 30")
    result = inspect(args.repo, args.limit)
    print(json.dumps(result, indent=2))
    return int(args.require_stable and not result["phase_zero_passed"])


if __name__ == "__main__":
    sys.exit(main())
