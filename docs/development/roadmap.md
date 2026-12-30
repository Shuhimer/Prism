# Improvement roadmap

English · [한국어](roadmap.ko.md)

The [implementation plan](implementation-plan.md) describes how to run each step. See [acceptance tests](acceptance-plan.md) for release criteria and [release readiness](release-readiness.md) for recorded evidence.

This roadmap is based on a review of `main` at commit `7cc2c05` on 2026-12-30. It replaces the review of `4d16b4b` from 2026-12-21. Each phase has an exit criterion. Start a phase when the previous one has met its criterion, unless an item is marked independent. [Developer guide](README.md)

## Current state

- `Validate Prism` has failed on eight consecutive nights, from 2026-12-22 to 2026-12-29. The push and the first nightly run on the same commit passed on 2026-12-21.
- The product tests are stable. In all nine nightly runs on `7cc2c05`, both backend engines, frontend, cluster and both browser jobs passed. DuckDB took 10 to 15 minutes and did not stall.
- The only failing check is the Python security audit. New advisories cover `pillow==13.0.0` and `lightgbm==4.7.0`. Both are the latest releases, and neither advisory lists a fixed version.
- The audit blocks every pull request, including changes that do not touch Python. All twelve open Dependabot PRs (#32 to #43) fail `Prism merge gate`.
- `main` still has no branch protection and no ruleset, and merged branches are not deleted automatically.

## Progress since the previous review

| Item | Status | Evidence |
| --- | --- | --- |
| Nightly stability | Product jobs stable | Nine nights without a backend, cluster or browser failure. The audit prevents the phase from closing. |
| REST health report | Done | `ab0784b` moved `tools/repository_health.py` to the REST API and separates evidence from the display limit. |
| Repository control checks | Added | `tools/main_controls.py` verifies PR runs, snapshots, active rules and restoration. The rules are not applied. |
| Performance policy | Added | `tools/performance_policy.py` warns about missing budgets and can require them. Both limits are still unset. |
| Dependabot #20 to #30 | Done | #31 merged nine updates with matching runtime pins. #20 and #25 were closed. |
| `agent.py` split | Partial | `4fc649e` extracted metadata collection. `agent.py` has 865 lines, down from 942. |
| Engine duplication | Partial | `4fc649e` shares table paging, and both engines agree on filtered totals. |
| Lint and format | Partial | `f8c8e6e` adds `frontend/src/features/modeling`. Four directories are covered in full. |
| Duplicate locale keys | Done | The [locale review](localization-inventory.md) keeps the remaining ten groups for context. |
| Fixed waits | Partial | About 430 `time.sleep` and `wait_for_timeout` calls remain. |

## Phase 0: Unblock the security gate (days)

Exit criterion: two consecutive nightly runs pass on the same `main` commit, and every accepted advisory has a recorded reason and expiry date.

| Advisory | Exposure in Prism | Action |
| --- | --- | --- |
| `pillow` GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) | A crafted image can crash a process that runs `ImageMath` integer division or modulo. Prism does not call `ImageMath`. | Accept temporarily. Upgrade when a fixed release appears. |
| `lightgbm` GHSA-fhjh-xqqj-cjf5 (CVE-2026-92786) | A crafted text model file can write out of bounds during SHAP prediction. Prism trains models in process, exports trees with `dump_model()` and does not load LightGBM model files or compute SHAP contributions. | Accept temporarily. Keep imported model files out of scope until a fixed release appears. |

- Done: `backend/security-exceptions.toml` accepts both advisories until 2027-01-29. `tools/audit_dependencies.py` rejects expired, outdated and unused entries. Contract tests fail if application code starts to use the affected functions.
- Done: the Trino profile audit now checks all 154 pins. Previously `pip-audit` ignored the nested runtime lock and checked only `trino`, so its earlier passing results did not cover the shared packages.
- Done: `Repository health` reports `failing` and fails after two failed nights.
- Remaining: confirm two consecutive nightly runs. Review both advisories by 2027-01-22, when the audit starts to warn.
- Do not downgrade Pillow. Version 12.3.0 has dozens of advisories that 13.0.0 fixes.

## Phase 1: Apply repository controls (days)

Exit criterion: no commit reaches `main` without `Prism merge gate` passing.

- Finish Phase 0 first. Requiring the gate while the audit fails would block every merge, including the fix.
- Verify a documentation PR, a dependency PR and a deliberately failing PR with `tools/main_controls.py`, as the [implementation plan](implementation-plan.md) describes.
- A repository administrator captures the current settings, imports `.github/main-ruleset.json`, enables automatic branch deletion and runs `--verify-active`. After that, changes reach `main` only through pull requests, including this roadmap.

### Dependency updates

Rebase these PRs after Phase 0. The five Python PRs change `backend/pyproject.toml` but not the runtime lock, so the `checks` job rejects them. The same mismatch affected the previous batch. Add a script or workflow that regenerates the lock for Dependabot branches.

| PR | Failures besides the audit | Proposal |
| --- | --- | --- |
| #34 `build-push-action` 7, #35 `setup-python` 7 | None | Merge separately. #35 also removes the Node.js 20 deprecation warning. |
| #36 npm minor and patch group | None | Merge. |
| #33 Node 26 build image | None | Node 26 is now LTS. Update the image and the Node version in CI together. |
| #43 BigQuery, #42 XGBoost | Lock mismatch | Update the lock. Run connector tests for #43 and model parity tests for #42. |
| #39 statsmodels 0.15 | Lock mismatch | Update the lock and compare numeric results for forecasts and mixed models. |
| #41 oracledb 26, #40 pandas 3 | Lock mismatch | Handle each major upgrade in its own PR. Check null, string and datetime behavior for pandas. |
| #37 `html-to-image` 2 | None | Compare exported chart images before merging. |
| #38 `lucide-react` 1.x | None | Hold for a UI review. |
| #32 Python 3.15 image | Image build | Close. `clickhouse-connect==0.15.1` has no compatible release. |

## Phase 2: Release acceptance (one to two weeks)

Exit criterion: one candidate image passes the [acceptance matrix](acceptance-plan.md), and the release record lists owners, skipped checks and measured recovery time.

| Item | Current state | Action |
| --- | --- | --- |
| Performance budgets | `PRISM_RENDER_P95_MS` and `PRISM_LOAD_BASELINE_JSON` are unset. Nightly runs collect timings without enforcing a limit. | Independent. Use the nine nightly samples to propose hosted limits, approve them, then set `PRISM_REQUIRE_PERFORMANCE_BUDGETS=true`. Measure on dedicated hardware before setting an SLA. |
| Candidate evidence | Decisions check an independently approved baseline. | Pin one candidate by commit and registry digest, and collect evidence in a fresh directory. |
| Recovery | The CronJob ships disabled. | Rehearse a restore into an empty isolated target. Record recovery point and elapsed time before enabling schedules. |
| Rollout | Migration and rollback records must name the same previous release. | Apply migrations first, check request tracing and user isolation on both replicas, and test a rollback against the upgraded schema. |
| Model provider and databases | Tested with a scripted provider and local services. | Test the configured provider with approved synthetic inputs and each production database driver. |

## Phase 3: Maintainability (ongoing)

Exit criterion: lint and format checks cover the whole repository, and timing-sensitive tests use condition-based waits.

- Extend whole-directory Ruff, Biome and Prettier checks one directory per PR, separate from behavior changes.
- Continue splitting `backend/app/agent.py`. Keep public imports, checkpoint behavior and resumption covered.
- Replace the remaining fixed waits with bounded state checks. Preserve tests that measure elapsed time on purpose.
- Continue consolidating DuckDB and Polars logic behind parity tests for nulls, time zones, decimal precision and cancellation.

## Deferred

- Python 3.13 or later base images: `clickhouse-connect==0.15.1` does not support Python 3.15. Check 3.13 and 3.14 against the full lock before choosing a target.
- `lucide-react` 1.x: a major upgrade with icon renames. Schedule it with a UI review.
