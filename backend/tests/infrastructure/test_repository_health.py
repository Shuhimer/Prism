"""A rerun, stale commit or manual dispatch cannot replace two green nights."""

import importlib.util
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


spec = importlib.util.spec_from_file_location(
    "repository_health",
    Path(__file__).resolve().parents[3] / "tools/repository_health.py",
)
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)


def run(day, event="schedule", passed=True, sha="candidate"):
    return dict(
        id=day,
        head_branch="main",
        created_at=f"2026-12-{day:02}T03:00:00Z",
        event=event,
        passed=passed,
        head_sha=sha,
        status="completed",
        conclusion="success" if passed else "failure",
        run_attempt=1,
        jobs=[dict(name="workspace", conclusion="success" if passed else "failure")],
    )


def test_phase_zero_needs_two_distinct_passing_nights_after_push():
    push = run(1, "push")
    good = [run(2), push, run(3)]
    result = health.evaluate(good, "candidate")
    assert result["phase_zero_passed"]
    assert result["phase_zero_status"] == "stable"
    evidence = result["phase_zero_evidence"]
    assert evidence["push"] == {
        "id": 1,
        "run_attempt": 1,
        "created_at": "2026-12-01T03:00:00Z",
    }
    assert [night["id"] for night in evidence["green_nights"]] == [3, 2]
    assert not health.evaluate([run(5), run(2), push], "candidate")["phase_zero_passed"]
    for invalid in (
        [run(3), run(3), push],
        [run(3), run(2, sha="old"), push],
        [run(3), run(2, "workflow_dispatch"), push],
        [run(4, passed=False), *good],
        [dict(run(3, passed=False), id=30), *good],
        [run(3), run(2)],
        [run(3), run(2), run(1, "push", passed=False)],
        [run(4, "push"), *good],
    ):
        result = health.evaluate(invalid, "candidate")
        assert not result["phase_zero_passed"]
        assert result["phase_zero_status"] == "collecting"


def test_repeated_failed_nights_are_reported_until_main_passes():
    bad = [run(day, passed=False, sha=f"commit-{day}") for day in (2, 3)]
    assert health.failed_nights([run(1), *bad]) == 2
    assert health.failed_nights([*bad, run(3, passed=False)]) == 2
    assert health.failed_nights([*bad, run(4, "push")]) == 0
    assert health.failed_nights([*bad, run(4)]) == 0
    assert health.failed_nights([*bad, run(4, "push", passed=False)]) == 2
    running = run(4, passed=False) | {"status": "in_progress"}
    assert health.failed_nights([*bad, running]) == 2


def test_distinguish_mixed_outcomes_from_regression_across_commits():
    assert health.rollup([run(2), run(1, passed=False)])[
        "mixed_results_same_commit"
    ] == ["workspace"]
    assert not health.rollup([run(2), run(1, passed=False, sha="old")])[
        "mixed_results_same_commit"
    ]


def pull(number=25, login="dependabot[bot]", **overrides):
    return {
        "number": number,
        "user": {"login": login},
        "title": "Update Azure",
        "head": {"ref": "dependabot/pip/azure", "sha": "dependabot-head"},
        "base": {"ref": "main", "sha": "candidate"},
        "state": "open",
        "mergeable": True,
        "mergeable_state": "clean",
        "draft": False,
        **overrides,
    }


def gate(**overrides):
    return {
        "name": health.GATE,
        "status": "completed",
        "conclusion": "success",
        "head_sha": "dependabot-head",
        "app": {"slug": "github-actions"},
        **overrides,
    }


def test_green_check_alone_does_not_authorize_an_update():
    assert (
        health.triage(
            pull(title="Bump lucide-react"), "candidate", [gate()], "candidate"
        )["action"]
        == "hold-runtime-or-icons"
    )
    for pr, merge_base in (
        (pull(), "old"),
        (pull(draft=True), "candidate"),
        (pull(mergeable=None, mergeable_state="unknown"), "candidate"),
        (pull(base={"ref": "main", "sha": "old"}), "candidate"),
    ):
        result = health.triage(pr, "candidate", [gate()], merge_base)
        assert result["action"] == "update-or-review"
        assert result["gate_passed"]
    assert (
        health.triage(pull(login="developer"), "candidate", [gate()], "candidate")
        is None
    )


def test_triage_requires_a_unique_completed_gate_from_actions_on_the_head():
    for checks in (
        [],
        [gate(head_sha="old")],
        [gate(app={"slug": "other-app"})],
        [gate(status="in_progress", conclusion=None)],
        [gate(), gate(conclusion="failure")],
    ):
        assert health.triage(pull(), "candidate", checks, "candidate") == {
            "number": 25,
            "gate_passed": False,
            "action": "resolve-checks",
        }


def test_inspect_uses_rest_and_finds_push_beyond_the_recent_history(monkeypatch):
    nightly = [run(day) for day in range(12, 0, -1)]
    push = dict(run(1, "push"), id=100, created_at="2026-11-30T03:00:00Z")
    dispatch = dict(run(13, "workflow_dispatch"), id=200)
    wrong_branch = dict(run(13), id=201, head_branch="topic")
    stale_push = dict(run(13, "push", sha="old"), id=202)
    recent = [dispatch, wrong_branch, stale_push, nightly[1], nightly[0], *nightly[2:]]
    detail_paths = []
    settings = {"delete_branch_on_merge": False}

    def fake_gh(method, endpoint):
        assert method == "api"
        url = urlsplit(endpoint)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        path = url.path.removeprefix("repos/owner/project")
        if path == "/branches/main":
            return {"commit": {"sha": "candidate"}, "protected": False}
        if path == "":
            return settings
        if path == "/compare/candidate...dependabot-head":
            assert query == {"per_page": "1"}
            return {"merge_base_commit": {"sha": "candidate"}}
        if path == "/pulls/25":
            return pull()
        offset = (int(query["page"]) - 1) * int(query["per_page"])
        size = int(query["per_page"])
        if path == "/actions/workflows/ci.yml/runs":
            assert query["branch"] == "main"
            source = recent
            if query.get("event") == "push":
                assert query["head_sha"] == "candidate"
                source = [stale_push, push]
            elif query.get("event") == "schedule":
                assert query["head_sha"] == "candidate"
                assert query["created"] == f">{push['created_at']}"
                source = nightly
            return {"workflow_runs": source[offset : offset + size]}
        if path.startswith("/actions/runs/"):
            run_id, attempts, attempt, suffix = path.removeprefix(
                "/actions/runs/"
            ).split("/")
            assert (attempts, attempt, suffix) == ("attempts", "1", "jobs")
            detail_paths.append((int(run_id), offset))
            jobs = [
                {"name": name, "conclusion": "success"}
                for name in sorted(health.EXPECTED)
            ]
            return {"jobs": jobs[offset : offset + size]}
        if path == "/pulls":
            assert query["state"] == "open" and query["base"] == "main"
            prs = [pull(number, "developer") for number in range(1, 6)] + [pull()]
            return prs[offset : offset + size]
        if path == "/commits/dependabot-head/check-runs":
            assert query["check_name"] == health.GATE and query["filter"] == "latest"
            return {"check_runs": [gate()]}
        assert path == "/rulesets"
        return []

    monkeypatch.setattr(health, "PAGE_SIZE", 5)
    monkeypatch.setattr(health, "gh", fake_gh)

    result = health.inspect("owner/project", 10)

    assert result["phase_zero_status"] == "stable"
    assert result["failed_nights"] == 0
    evidence = result["phase_zero_evidence"]
    assert evidence["push"]["id"] == 100
    assert [night["id"] for night in evidence["green_nights"]] == list(range(12, 0, -1))
    assert [run["id"] for run in result["runs"]] == [202, *range(12, 3, -1)]
    assert result["jobs"][health.GATE]["success"] == 10
    assert (100, 10) in detail_paths
    assert result["dependabot"] == [
        {"number": 25, "gate_passed": True, "action": "verify-runtime-lock"}
    ]

    assert result["delete_on_merge"] is False
    settings.clear()
    restricted = health.inspect("owner/project", 10)
    assert restricted["delete_on_merge"] is None
    assert restricted["phase_zero_evidence"] == evidence
