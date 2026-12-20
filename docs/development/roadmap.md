# Improvement roadmap

English · [한국어](roadmap.ko.md)

The [implementation plan](implementation-plan.md) updates sequencing and identifies parallel work. See [acceptance tests](acceptance-plan.md) for release criteria and [release readiness](release-readiness.md) for recorded evidence.

This roadmap is based on a review of `main` at commit `7bc8c9d` on 2026-12-19. It replaces the review of `32a86c5` from 2026-12-17. Each phase has an exit criterion. Start a phase when the previous one has met its criterion, unless an item is marked independent. [Developer guide](README.md)

## Implementation update

- Default Python and npm audits feed the merge check. Trino 0.341.0 removes the orjson dependency and has an independent audit.
- Candidate checks cover container identity, recovery reports, repeated loads and agent trials. Helm can pin the application by registry digest.
- Chat orchestration and budgets are separate. Engines share source guards and connectors share HTTP target handling. Two directories now have full lint coverage.
- Hosted PR verification, repository protection, dedicated performance comparisons, live provider and DB checks and isolated recovery remain release conditions. Follow the [delivery order](implementation-plan.md).

## Review baseline at 7bc8c9d

- `main` is green. `Validate Prism` passed on `7bc8c9d` for the push and for the nightly schedule, including both backend engines, frontend, cluster, both browser shards and the `Prism merge gate` job.
- Most items from the previous review are implemented. The table below lists them.
- `main` still has no branch protection, and merged branches are not deleted automatically. The workflow provides the gate, but a repository administrator must require it.
- The `Security audit` workflow has not run since the dependency upgrade. Its last result, on `32a86c5`, predates the fixed locks.

## Progress since the previous review

| Item | Status | Evidence |
| --- | --- | --- |
| Shared test helper | Done | `d716a5e` moved the agent polling helper to `backend/tests/support/`. |
| FileLock, Paramiko, Pillow | Done | The runtime lock has `filelock==4.6.1`, `paramiko==5.1.0` and `pillow==13.0.0` (`6643179`). |
| orjson | Removed | The optional Trino 0.341.0 lock no longer needs orjson. |
| Merge gate and CI cost | Workflow done | `461792e` added `Prism merge gate`, nightly runs and sharded browser jobs. Protection is not enabled. |
| Request IDs and JSON logs | Done | `X-Request-ID` propagates to jobs. `PRISM_LOG_FORMAT=legacy` restores the old format. |
| Metrics | Done | Protected scrape listener in `backend/app/cluster/metrics.py` with opt-in Helm monitoring (`8802a0f`). |
| Scheduler warnings | Done | `managed_sources.py` logs enumeration and per-workspace failures with rate limiting. |
| Scheduled backup | Done | Opt-in `backup.yaml` CronJob with time-limited maintenance windows and `tools/scheduled_recovery.py`. |
| MCP quotas | Done | Shared quotas return 429 or fail closed with 503 (`e2610bd`). |
| Chart drafts and favicon | Done | `49a4d1d` and `41f7557` guard drafts across navigation and AI edits. `index.html` links `/prism.svg`. |
| S3 rebinding and proxy | Done | `569a29a` pins S3 addresses and adds an explicit HTTPS proxy policy. |
| Lint and format | Done for changed files | `32a1007` runs pinned Ruff, Biome and Prettier on changed sources. |
| `agent.py` split | In progress | Runtime orchestration and budget tracking now live behind the existing public API. |
| Engine duplication | Partial | `0bfc059` shares cross-filter validation. Other engine and connector HTTP paths remain separate. |
| Fixed waits | Partial | Browser scripts use ephemeral listeners (`7ddc2a2`). About 450 `time.sleep` and `wait_for_timeout` calls remain. |
| Duplicate locale keys | Started | `scripts/inventory-locale-duplicates.mjs` reports 108 English groups. One control group has migrated. |

## Phase 1: Apply repository controls (days)

Exit criterion: no commit reaches `main` without `Prism merge gate` passing, and `Security audit` passes on `main`.

- Run `Security audit` manually on `main` to confirm the new runtime lock. Audit the Trino profile separately.
- Check the gate with a documentation-only PR, a passing code PR and a deliberately failing branch, as described in [release readiness](release-readiness.md#repository-controls).
- A repository administrator exports the current rules, requires pull requests and `Prism merge gate` on `main`, restricts bypass and enables automatic branch deletion.
- Remove merged branches only after checking open PRs.

## Phase 2: Release acceptance (one to two weeks)

Exit criterion: one candidate image passes the [acceptance matrix](acceptance-plan.md), and the release record lists owners, skipped checks and measured recovery time.

| Item | Current state | Action |
| --- | --- | --- |
| Container smoke | Baseline CI passed | Repeat with the release digest. |
| Recovery | The CronJob ships disabled. | Rehearse a restore on isolated infrastructure before enabling schedules. Record recovery point and elapsed time. |
| Trino profile | 0.341.0 lock audit passed | Run the manual profile workflow against the temporary server. |
| Rollout | API, workers and dispatcher must change together. | Apply migrations first, then confirm one request ID spans HTTP, dispatch and retries across replicas. |
| Performance | Two three-round runs showed variability at low concurrency. | Repeat on dedicated hardware before setting an SLA. |
| Model provider | Tested with a scripted SSE provider. | Test the configured provider with approved synthetic inputs. |

## Phase 3: Maintainability (ongoing)

Exit criterion: lint and format checks cover the whole repository, and timing-sensitive tests use condition-based waits.

- Extend Ruff, Biome and Prettier from changed files to whole directories, one directory per PR, separate from behavior changes.
- Keep testing agent import compatibility and worker resume behavior after extracting the run loop and budgets.
- Replace the remaining fixed waits with bounded state checks. Start with tests that failed intermittently in CI.
- Migrate duplicate locale groups one screen at a time, starting with the 20 groups with exact matches in all 12 locales. Remove legacy aliases after their callers migrate.
- Consolidate DuckDB and Polars logic and the connector HTTP paths after parity tests cover nulls, time zones, decimal precision, cancellation and destination validation.

## Deferred

- Node 25 and Python 3.13 base images: Node 25 is not an LTS release, and Python 3.13 needs a dependency compatibility check. Revisit when Node 26 LTS is available.
- `lucide-react` 1.x: a major upgrade with icon renames. Schedule it with a UI review.
