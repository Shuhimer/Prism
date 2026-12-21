# Improvement roadmap

English · [한국어](roadmap.ko.md)

The [implementation plan](implementation-plan.md) updates sequencing and identifies parallel work. See [acceptance tests](acceptance-plan.md) for release criteria and [release readiness](release-readiness.md) for recorded evidence.

This roadmap is based on a review of `main` at commit `6a8e696` on 2026-12-21. It replaces the review of `7bc8c9d` from 2026-12-19. Each phase has an exit criterion. Start a phase when the previous one has met its criterion, unless an item is marked independent. [Developer guide](README.md)

## Verification after implementation

The push at `51b671c` passed. Subsequent changes automate settings readiness checks, backend stall diagnostics, candidate evidence checks, performance measurements and repository monitoring. Follow the [implementation plan](implementation-plan.md) to verify scheduled runs on the latest commit and PR behavior before enabling protection. The tables below record the original review.

## State at 6a8e696

- `main` is failing again. `Validate Prism` failed on `6a8e696` for both the push and the nightly run, and `Prism merge gate` reported the failure. The last green revision is `33f7a86`.
- The default Python and npm audits now run inside `Validate Prism` and passed. The separate Trino profile audit passed with Trino 0.341.0, which no longer needs orjson.
- `main` still has no branch protection and no ruleset, and merged branches are not deleted automatically. `.github/main-ruleset.json` is ready to import.
- Eleven Dependabot pull requests are open (#20 to #30), including major upgrades that this roadmap defers.

## Progress since the previous review

| Item | Status | Evidence |
| --- | --- | --- |
| Security audits in the merge gate | Done | `ad61980` runs default audits as part of `Validate Prism` and isolates optional Trino findings. |
| orjson | Removed | `823705d` moved the optional profile to Trino 0.341.0 and checks lock parity. |
| Main branch controls | Prepared | `6824a57` added an importable ruleset in `.github/main-ruleset.json`. It is not applied. |
| Image digests and candidate evidence | Done | `2a612e9` pins deployment images by digest and checks evidence against measured thresholds. `6a8e696` keeps tag-only upgrades working with older Helm values. |
| Mixed workload checks | Done | `39601e1` repeats authenticated workloads and rejects incomplete or slower samples. |
| Connector HTTP paths | Done | `44bc8ec` shares validated HTTPS targets across probes, REST pages and imports. |
| Engine duplication | Partial | `f2a7415` shares Parquet path and graph boundaries and reuses Polars profile definitions. |
| `agent.py` split | Partial | `4f777f8` moved orchestration and budgets to `agent_support/run.py`. `agent.py` has 1,160 lines, down from 1,548. |
| Lint and format | Partial | `5c09477` enforces whole-directory checks for job admission and UI schedulers. Other directories check changed files only. |
| Duplicate locale keys | Partial | `ff57ae9` separates exact translations and migrated relationship search labels. The inventory still reports 108 English groups, 20 of them exact in all 12 locales. |
| Fixed waits | Partial | `a51601f` replaced several browser waits with state checks. About 440 `time.sleep` and `wait_for_timeout` calls remain. |

## Phase 0: Restore a green `main` (days)

Exit criterion: `Validate Prism` passes on `main` for a push and for two consecutive nightly runs.

| Item | Evidence | Action |
| --- | --- | --- |
| Browser workspace job fails | Both runs on `6a8e696` time out in `tools/ux_review_browser.py` at the mining page: `Locator.bounding_box` cannot find the model persistence checkbox. `a51601f` removed the fixed wait after navigation, so `closed.count()` can run before the collapsed settings render and skip opening them. | Wait for the `details` element that contains `.analysis-persist-option`, open it if closed, then measure the checkbox. Run the workspace browser job twice. |
| DuckDB backend job hangs | The nightly DuckDB job ran into the 30-minute limit and was cancelled. The push run finished in 15 minutes, and Polars finished in 13. No log was kept for the cancelled job. | Add a per-test timeout with a stack dump (for example `pytest-timeout` or `faulthandler_timeout`) so a hang names the test. Fix the test once it is identified. |

## Phase 1: Apply repository controls (days)

Exit criterion: no commit reaches `main` without `Prism merge gate` passing.

- Check the gate with a documentation-only PR, a passing code PR and a deliberately failing branch, as described in [release readiness](release-readiness.md#repository-controls). Phase 0 shows that direct pushes currently reach `main` without the gate.
- A repository administrator imports `.github/main-ruleset.json`, confirms that it requires `Prism merge gate` and restricts bypass, and enables automatic branch deletion.
- Triage the open Dependabot PRs. Merge the minor updates after the gate passes. Close or hold #20 (Python 3.15 base image) and #25 (`lucide-react` 1.x), which this roadmap defers. #26 only raises the FileLock floor to the version already locked.

## Phase 2: Release acceptance (one to two weeks)

Exit criterion: one candidate image passes the [acceptance matrix](acceptance-plan.md), and the release record lists owners, skipped checks and measured recovery time.

| Item | Current state | Action |
| --- | --- | --- |
| Container smoke | Baseline CI passed. Images can be pinned by digest. | Repeat with the release digest and record it in the candidate evidence. |
| Recovery | The CronJob ships disabled. | Rehearse a restore on isolated infrastructure before enabling schedules. Record recovery point and elapsed time. |
| Trino profile | The 0.341.0 lock audit passed. | Run the manual profile workflow against a temporary Trino server. |
| Rollout | API, workers and dispatcher must change together. | Apply migrations first, then confirm one request ID spans HTTP, dispatch and retries across replicas. |
| Performance | Repeated runs reject slow samples, but low-concurrency results vary. | Repeat on dedicated hardware before setting an SLA. |
| Model provider and databases | Tested with a scripted SSE provider and local services. | Test the configured provider with approved synthetic inputs and each production database driver. |

## Phase 3: Maintainability (ongoing)

Exit criterion: lint and format checks cover the whole repository, and timing-sensitive tests use condition-based waits.

- Extend whole-directory Ruff, Biome and Prettier checks one directory per PR, separate from behavior changes.
- Continue splitting `backend/app/agent.py`. Keep testing public imports and worker resume behavior.
- Replace the remaining fixed waits with bounded state checks. When removing a wait, wait for the element the next step uses, not only for navigation to finish. The Phase 0 failure came from this gap.
- Completed migration of 20 exact duplicate groups. Check new matches for field IDs and context.
- Continue consolidating DuckDB and Polars logic behind parity tests for nulls, time zones, decimal precision and cancellation.

## Deferred

- Node 25 and Python 3.13 or later base images: Node 25 is not an LTS release, and newer Python releases need a dependency compatibility check. Revisit when Node 26 LTS is available.
- `lucide-react` 1.x: a major upgrade with icon renames. Schedule it with a UI review.
