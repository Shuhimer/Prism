"""A rerun, stale commit or manual dispatch cannot replace two green nights."""

import importlib.util
from pathlib import Path


spec = importlib.util.spec_from_file_location(
    "repository_health",
    Path(__file__).resolve().parents[3] / "tools/repository_health.py",
)
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)


def run(day, event="schedule", passed=True, sha="candidate"):
    return dict(
        created_at=f"2026-12-{day:02}T03:00:00Z",
        event=event,
        passed=passed,
        head_sha=sha,
        jobs=[dict(name="workspace", conclusion="success" if passed else "failure")],
    )


def test_phase_zero_needs_two_distinct_passing_nights_after_push():
    push = run(1, "push")
    good = [run(3), run(2), push]
    assert health.evaluate(good, "candidate")["phase_zero_passed"]
    assert not health.evaluate([run(5), run(2), push], "candidate")["phase_zero_passed"]
    for invalid in (
        [run(3), run(3), push],
        [run(3), run(2, sha="old"), push],
        [run(3), run(2, "workflow_dispatch"), push],
        [run(4, passed=False), *good],
        [run(3), run(2)],
        [run(4, "push"), *good],
    ):
        assert not health.evaluate(invalid, "candidate")["phase_zero_passed"]


def test_distinguish_mixed_outcomes_from_regression_across_commits():
    assert health.rollup([run(2), run(1, passed=False)])[
        "mixed_results_same_commit"
    ] == ["workspace"]
    assert not health.rollup([run(2), run(1, passed=False, sha="old")])[
        "mixed_results_same_commit"
    ]


def test_green_check_alone_does_not_authorize_an_update():
    pr = dict(
        author={"login": "app/dependabot"},
        number=25,
        title="Bump lucide-react",
        headRefName="dependabot/npm_and_yarn/frontend/lucide-react",
        statusCheckRollup=[{"name": health.GATE, "conclusion": "SUCCESS"}],
    )
    assert health.triage(pr, "candidate")["action"] == "hold-runtime-or-icons"
    pr.update(title="Update Azure", baseRefOid="old")
    assert health.triage(pr, "candidate")["action"] == "update-or-review"
    pr["author"]["login"] = "developer"
    assert health.triage(pr, "candidate") is None
