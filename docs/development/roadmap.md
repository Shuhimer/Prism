# Improvement roadmap

English · [한국어](roadmap.ko.md)

The [implementation plan](implementation-plan.md) describes how to run each step. See [acceptance tests](acceptance-plan.md) for release criteria and [release readiness](release-readiness.md) for recorded evidence.

This roadmap is based on a review of `main` at commit `7cc2c05` on 2026-12-30. It replaces the review of `4d16b4b` from 2026-12-21. Each phase has an exit criterion. Start a phase when the previous one has met its criterion, unless an item is marked independent. [Developer guide](README.md)

## State before #44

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

Exit criterion: the push run and a later manual `Validate Prism` run pass on the same `main` commit, and every accepted advisory has a recorded reason and expiry date.

| Advisory | Exposure in Prism | Action |
| --- | --- | --- |
| `pillow` GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) | A crafted image can crash a process that runs `ImageMath` integer division or modulo. Prism does not call `ImageMath`. | Accept temporarily. Upgrade when a fixed release appears. |
| `lightgbm` GHSA-fhjh-xqqj-cjf5 (CVE-2026-92786) | A crafted text model file can write out of bounds during SHAP prediction. Prism trains models in process, exports trees with `dump_model()` and does not load LightGBM model files or compute SHAP contributions. | Accept temporarily. Keep imported model files out of scope until a fixed release appears. |

- Done: `backend/security-exceptions.toml` accepts both advisories until 2027-01-29. `tools/audit_dependencies.py` rejects expired, outdated and unused entries. Contract tests fail if application code starts to use the affected functions.
- Done: the Trino profile audit now checks all 154 pins. Previously `pip-audit` ignored the nested runtime lock and checked only `trino`, so its earlier passing results did not cover the shared packages.
- Done: timed runs are removed. CI runs on pull requests, pushes to `main` and on demand. `Repository health` fails when the latest run on `main` failed.
- Remaining: confirm one manual run on the current `main` commit. Review both advisories by 2027-01-22, when the audit starts to warn. No timed run will show the warning, so set a reminder.
- Do not downgrade Pillow. Version 12.3.0 has dozens of advisories that 13.0.0 fixes.

## Phase 1: Apply repository controls (days)

Exit criterion: no commit reaches `main` without `Prism merge gate` passing.

- Finish Phase 0 first. Requiring the gate while the audit fails would block every merge, including the fix.
- Verify a documentation PR, a dependency PR and a deliberately failing PR with `tools/main_controls.py`, as the [implementation plan](implementation-plan.md) describes.
- A repository administrator captures the current settings, imports `.github/main-ruleset.json`, enables automatic branch deletion and runs `--verify-active`. After that, changes reach `main` only through pull requests, including this roadmap.

### Dependency updates

After #44, the full CI suite and Trino audit passed on `4ca7aa2`. Align Python minimum versions and shared runtime pins in the same PR. Confirm a new manual pass on the resulting main revision.

| PR | Decision | Evidence and follow-up |
| --- | --- | --- |
| #33 Node.js | Integrated | Docker builds, CI and `.nvmrc` use 26 LTS. |
| #34, #35 GitHub Actions | Integrated | Use `build-push-action` 7 and `setup-python` 7 in every Python setup step. |
| #36 Frontend | Integrated | Tests and build passed with TypeScript 7.1.2 and Vite 8.4.5. |
| #43 BigQuery | Integrated | Both the minimum version and runtime pin are 3.47.2. |
| #41 oracledb 26.2.0 | Verified in #45 | The [Oracle Free round trip](https://github.com/Shuhimer/Prism/actions/runs/52674351517/job/163012939484) passed after checking read-only fixture readiness following DDL. Production queries are not retried. |
| #37 html-to-image 2.2.1 | Integrated | Restore 1.x font sizing in export clones only. With identical icons, fonts and timestamps, the Korean 1600×1352 PNG, dashboard screenshot and chart canvas matched pixel for pixel. |
| #38 lucide-react 1.x | Integrated | All 168 imported icons resolved. The updated SVGs changed four pixels in the sample PNG independently of #37. The chart canvas was unchanged. |
| #39 statsmodels 0.15 | Closed without upgrade | A [likelihood change](https://github.com/statsmodels/statsmodels/blob/v0.15.0/statsmodels/tsa/exponential_smoothing/ets.py#L1129-L1141) shifted multiplicative ETS forecasts by up to 0.591447. Include `formulaic==1.2.2` and `interface_meta==2.0.1` when reevaluating. |
| #42 XGBoost CPU 3.5 | Closed without upgrade | A [multiclass Hessian change](https://github.com/dmlc/xgboost/blob/v3.5.0/src/objective/multiclass_obj.cc#L57-L68) changed 6 of 54 and 1 of 54 predicted labels in the two holdouts. |
| #40 pandas 3 | Closed | Prophet 1.2.2 requires pandas below 3. Upgrade pandas 3 with Prophet 1.6.0, which removes this cap. Compare nulls, strings, datetimes and forecasts. |
| #32 Python 3.15 | Closed | `clickhouse-connect==0.15.1` requires Python below 3.15. Retest the image with a compatible driver. |

Numerical comparisons used two seeded 216-row fixtures. ARIMA, SARIMA, Holt–Winters, additive ETS, mixed effects, XGBoost regression and binary classification matched. Keep the current pins. For the next candidate, use seeds 714 and 2026, the same input order, split and parameters, and a fixed thread count. Compare the 12-step forecasts, holdout errors, class probabilities and predicted labels. Keep existing numerical tolerances and require identical labels. If an intentional upstream change breaks parity, document the affected models and obtain approval for retraining and a new baseline before upgrading.

## Phase 2: Release acceptance (one to two weeks)

Exit criterion: one candidate image passes the [acceptance matrix](acceptance-plan.md), and the release record lists owners, skipped checks and measured recovery time.

| Item | Current state | Action |
| --- | --- | --- |
| Performance budgets | `PRISM_RENDER_P95_MS` and `PRISM_LOAD_BASELINE_JSON` are unset. Push and manual runs collect timings without enforcing a limit. | Independent. Use the nine nightly samples to propose hosted limits, approve them, then set `PRISM_REQUIRE_PERFORMANCE_BUDGETS=true`. Measure on dedicated hardware before setting an SLA. |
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
