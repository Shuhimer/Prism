# Improvement roadmap

English · [한국어](roadmap.ko.md)

The [implementation plan](implementation-plan.md) updates sequencing and identifies parallel work. See [acceptance tests](acceptance-plan.md) for release criteria and [release readiness](release-readiness.md) for recorded evidence.

This roadmap is based on a review of `main` at commit `4d16b4b` on 2026-12-21. It replaces the review of `6a8e696` from the same day. Each phase has an exit criterion. Start a phase when the previous one has met its criterion, unless an item is marked independent. [Developer guide](README.md)

## Implementation since 7b3c2d7

- The REST health report checks scheduled evidence separately from its display window. The [implementation plan](implementation-plan.md) includes read-only PR, policy and restoration checks and optional enforcement of both performance settings.
- The release decision checks an independently approved baseline and requires the migration and rollback records to identify the same previous release.
- Agent metadata collection and table page construction now have dedicated modules. Both engines agree on filtered totals beyond the last column. The Q-Q browser test waits for the drawn surface and transitions. Formatting now covers the modeling directory. The [locale review](localization-inventory.md) retains the ten normalized groups for context.
- Hosted nightlies, administrator activation, dependency merges and deployment rehearsals remain separate milestones.

## State at the 4d16b4b review

- `main` is green on push. `Validate Prism` passed on `51b671c` and on `4d16b4b`, including both backend engines, both browser shards, cluster, the Python and npm audits and `Prism merge gate`. The Trino profile audit also passed.
- No scheduled run has covered the fixes yet. The last nightly run, on `6a8e696`, failed. The first daily `Repository health` run is scheduled after this review.
- `main` still has no branch protection and no ruleset, and merged branches are not deleted automatically.
- Eleven Dependabot pull requests (#20 to #30) are open. Ten were opened against `7bc8c9d` and do not include the current checks.

## Progress since the previous review

| Item | Status | Evidence |
| --- | --- | --- |
| Browser workspace failure | Fixed on push | `7917825` waits for the active analysis and preparation disclosures before measuring their controls. |
| DuckDB stall diagnostics | Done | `dfd2e31` records the active test, a watchdog stack and durations. `9a208b2` hardens watchdog reporting. `4870b29` closes DuckDB safely after interrupts. |
| Stability monitoring | Added | `4fc0622` adds `tools/repository_health.py` and the daily `health.yml` workflow, which check consecutive hosted runs and dependency PR status. |
| Performance budgets | Added | `15e96d7` collects hosted health, UI latency, memory and Trino evidence and enforces configured budgets. |
| Release decisions | Added | `36a092e` binds release decisions to candidate evidence, baseline, operators and rollout checks. |
| Duplicate locale keys | Exact groups done | `8bc0a53` merged all 20 exact groups. The inventory reports 10 groups that match after normalization and none that are exact. |
| `agent.py` split | Partial | `e453c1f` extracted authorized result projection. `agent.py` has 942 lines, down from 1,160. |
| Engine duplication | Partial | `4870b29` shares query admission and scalar conversion. |
| Lint and format | Partial | `235dfa6` adds `backend/app/bootstrap` and `frontend/src/lib`. Three directories are covered in full. |
| Fixed waits | Partial | About 440 `time.sleep` and `wait_for_timeout` calls remain. |

## Phase 0: Confirm a stable `main` (days)

Exit criterion: one push and two consecutive scheduled runs of `Validate Prism` pass on the same `main` commit, and `Repository health` reports stable.

- Watch the next two nightly runs. A pushed commit restarts the count, so group documentation and maintenance commits.
- If the DuckDB job stalls again, read the test name and stack from the Actions summary and fix that test before other work.
- REST migration complete. Check the phase status and run IDs in the Actions summary.

## Phase 1: Apply repository controls (days)

Exit criterion: no commit reaches `main` without `Prism merge gate` passing.

- Check the gate with a documentation-only PR, a dependency PR and a deliberately failing test PR, as the [implementation plan](implementation-plan.md) describes.
- A repository administrator exports the current rules, imports `.github/main-ruleset.json`, confirms that it requires `Prism merge gate` and restricts bypass, and enables automatic branch deletion. After that, changes reach `main` only through pull requests, including documentation like this roadmap.
- Triage the Dependabot PRs after asking Dependabot to rebase them on the current `main`:

| PR | Gate on its base | Proposal |
| --- | --- | --- |
| #21 `setup-node` 7, #22 `setup-helm` 5, #23 `cache` 6 | Passed | Merge one at a time as separate Actions changes. |
| #24 npm minor and patch group, #26 FileLock floor, #28 Azure Storage Blob | Passed | Rebase, then merge. #26 only raises the floor to the locked version. |
| #27 FastAPI, #29 BigQuery Storage, #30 PyMySQL | Failed | Rebase. If the gate still fails, update the runtime lock with the new minimum and run the connector tests. |
| #20 Python 3.15 base image | Failed | Close. Deferred below. |
| #25 `lucide-react` 1.x | Passed | Hold for a UI review. Deferred below. |

## Phase 2: Release acceptance (one to two weeks)

Exit criterion: one candidate image passes the [acceptance matrix](acceptance-plan.md), and the release record lists owners, skipped checks and measured recovery time.

| Item | Current state | Action |
| --- | --- | --- |
| Candidate evidence | Decisions are bound to candidate evidence and baseline. | Pin one candidate by commit and registry digest, and collect evidence in a fresh directory. |
| Performance budgets | Checks exist, but `PRISM_RENDER_P95_MS` and `PRISM_LOAD_BASELINE_JSON` are not set, so PRs are not compared with a baseline. | Measure on dedicated hardware, approve the limits, and set both repository variables. |
| Recovery | The CronJob ships disabled. | Rehearse a restore into an empty isolated target. Record recovery point and elapsed time before enabling schedules. |
| Rollout | API, workers and dispatcher must change together. | Apply migrations first, check request tracing and user isolation on both replicas, and test a rollback against the upgraded schema. |
| Model provider and databases | Tested with a scripted provider and local services. | Test the configured provider with approved synthetic inputs and each production database driver. |

## Phase 3: Maintainability (ongoing)

Exit criterion: lint and format checks cover the whole repository, and timing-sensitive tests use condition-based waits.

- Extend whole-directory Ruff, Biome and Prettier checks one directory per PR, separate from behavior changes.
- Continue splitting `backend/app/agent.py`. Keep public imports, checkpoint behavior and resumption covered.
- Replace the remaining fixed waits with bounded state checks. Wait for the element the next step uses, not only for navigation to finish. Preserve tests that measure elapsed time on purpose.
- Review the 10 normalized duplicate locale groups by context. Preserve field and tool identifiers.
- Continue consolidating DuckDB and Polars logic behind parity tests for nulls, time zones, decimal precision and cancellation.

## Deferred

- Node 25 and Python 3.13 or later base images: Node 25 is not an LTS release, and newer Python releases need a dependency compatibility check. Revisit when Node 26 LTS is available.
- `lucide-react` 1.x: a major upgrade with icon renames. Schedule it with a UI review.
