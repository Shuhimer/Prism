# Prism implementation plan

English · [한국어](implementation-plan.ko.md) · [Roadmap](roadmap.md) · [Acceptance tests](acceptance-plan.md)

**Proposed work at `338e10b`.** Start with CI-1. The [latest run at this revision](https://github.com/Shuhimer/Prism/actions/runs/49951866417) failed the same architecture contract on both engines. The [security audit](https://github.com/Shuhimer/Prism/actions/runs/49370036027) ran on `32a86c5`, whose runtime lock is unchanged here. The roadmap records the original review. Use this plan to sequence implementation.

[Implementation status and release conditions](release-readiness.md)

## Delivery order

| Target window | Lead | Work and dependencies |
| --- | --- | --- |
| Days 1–3 | Backend and CI | CI-1 first. Start SEC-1, SEC-2 and OPS-1 independently. Capture performance baselines before changing queries. |
| Weeks 1–2 | Repository admin, platform | Prove CI-2 on a PR before enabling protection. Start SEC-3, UX-1 and the independent favicon change. |
| Weeks 2–4 | Operations and data | OPS-2 uses OPS-1 identifiers. Begin OPS-3 rehearsals on isolated infrastructure. NET-1 depends on SEC-2. |
| Weeks 4–6 | QA and release owner | Run the acceptance matrix against one candidate image. Review remaining risks and restore evidence before rollout. |
| Continuous | Module owners | Introduce MAINT-1 and MAINT-2 in small PRs after tests cover the affected boundary. |

Windows overlap and are estimates. Use one independently reversible change per PR. Record its ID, owner, SHA, affected modes, skipped checks, evidence and rollback command. Keep unrestricted development separate from release approval. A pending upstream fix permits parallel work, but the security gate remains open.

## Restore CI and prevent regressions

### CI-1 · Shared test helper

Move `wait_for_run` from `backend/tests/ai/test_durable_agent_slices.py` to `backend/tests/support/agent.py`. Import it from both the original module and `test_sensitive_approval.py`. Preserve the monotonic deadline, paused-state handling and failure diagnostics. Add the architecture test to the early `checks` job. Run each caller alone, then both engine suites. Close when the failing import disappears and both jobs pass. Revert the helper and its callers together if collection breaks.

### SEC-1 · Runtime dependencies

1. Reproduce the Python audit from `.github/workflows/security-audit.yml`. Record package, advisory ID, affected version and fixed versions. Deduplicate by package and ID. The run printed 46 rows, including a repeated Paramiko ID. Refresh this inventory before choosing versions.
2. Change `backend/pyproject.toml` and `requirements-runtime.lock` together. Test patched FileLock 4.x and Paramiko 5.x in separate PRs. Check multiprocess cache contention, timeout and worker termination in `cluster/blobs.py`. Exercise SFTP discovery, transfer and rejected host keys in both connector paths. Verify a clean install, dependency locks and runtime image.
3. Trino requires orjson on CPython. If the new audit still has no fixed version, check a compatible Trino release and evaluate a separately installed Trino extra. Preserve existing installations and show driver availability in connector settings. Do not remove a lock entry alone or silently disable Trino. Record any exception with affected builds, compensating controls, owner and expiry. Require a new audit after remediation. Roll back a broken upgrade by reverting its lock and image together, keeping affected routes isolated.

### CI-2 · Merge policy and cost

- Add a stable final job in `.github/workflows/ci.yml` with `if: always()`. Require successful change detection and checks. For code changes require frontend and both backend matrix legs. Allow skips only for confirmed documentation-only changes. Fail on cancellation or unknown paths. Include build scripts, lock files, Makefile and workflow changes in detection.
- Keep full browser and cluster runs on main, manual and nightly triggers. Also run the relevant suite before merging high-risk changes to authorization, migrations, storage, deployment or UI workflows. Inventory browser entry points and their child scripts. Group by required services, shard, cap runtime and retain sanitized failure artifacts. Run the security audit on dependency PRs as well as weekly.
- Exercise a documentation PR, a passing code PR and a deliberately failing test branch. After observing the final check name, the administrator requires PRs and that check on main, restricts bypass and enables automatic branch deletion. Keep the prior ruleset for recovery. Restore wider CI coverage before relaxing any failed path filter.

## Connectors and MCP

**SEC-2 · S3.** Route user-configured endpoints in `backend/app/connectors.py` and `features/connections/probes.py` through one destination policy and pinned connection factory in `net_safety.py`. Validate every resolved address, bind the connection to an approved address, preserve the signed authority, TLS name and certificate checks, and repeat validation on retries or changed destinations. Verify path-style and virtual-host addressing. Keep operator-managed blob storage, signed upload URLs and JDBC bootstrap distinct. Simulate a changed DNS response and redirect in isolated tests. If enforcement fails, disable the affected custom endpoint path.

**NET-1 · Corporate proxy.** Keep direct connections as the default. Add an explicit deployment setting and secret reference. Support HTTPS tunnels only when the proxy can connect to the approved IP while preserving the original TLS hostname. Reject unsupported configurations without direct fallback. Test bypass lists, redirects, denied targets, timeouts, authentication failure and credential redaction. Revert by removing the proxy setting. Document any unsupported protocols in both installation guides.

**SEC-3 · MCP usage.** Preserve the existing `activity.safe_record` call in `features/mcp/transport.py`. Add server-side quotas by authenticated workspace and subject, with a stricter budget for analysis submissions. Use atomic expiring counters in PostgreSQL across pods and SQLite locally. Check limits before dispatch, return HTTP 429 with `Retry-After`, and record throttling without arguments, raw tool names from unknown calls, tokens or results. Test simultaneous calls on two replicas, isolation, reset, disabled mode and counter-store outages. Fail closed for submissions. Disable MCP if safe enforcement is unavailable.

## Operations and recovery

**OPS-1 · Trace requests.** Generate an ID in `bootstrap/application.py`, return it in `X-Request-ID` and propagate it through `jobs.py`, `cluster/repository.py`, dispatcher and workers. Keep it out of cache and idempotency keys. Log JSON events with route template, job, attempt, duration and outcome. Reset context after use. In `managed_sources.local_scheduler`, log both enumeration failures and individual workspace failures with rate-limited warnings. Inject a failing workspace, verify another still refreshes and trace one retried job end to end. Retain the existing log format as a rollout fallback.

**OPS-2 · Metrics.** Reuse `cluster/metrics.py` on an internal, access-controlled listener. Keep workspace `/api/operations` scoped. Add opt-in Helm ServiceMonitor, alert rules and a queue dashboard. Keep the CLI exporter available. Test default and enabled renders, missing CRDs, public ingress denial, stale scrapes and a synthetic queue backlog. Use [operating thresholds](../operations/monitoring-gc.md), avoid per-job labels and double-counting across replicas. Disable the scrape resources independently of the API.

**OPS-3 · Scheduled backup.** Package `tools/backup_restore.py` and compatible PostgreSQL clients in a dedicated image. Ship a disabled Helm CronJob with encrypted storage, separate source and restore credentials, a shared maintenance lock and an expiring maintenance-window authorization. Require paused writers, GC and uploads, and drained jobs. Never set `--quiesced` solely because a timer fired. Verify each archive, periodically rehearse on fresh isolated targets and measure recovery point and elapsed recovery time. Check model signatures, access grants and object hashes. On failure suspend scheduling, retain the last verified archive and quarantine partial targets. Follow the [restore runbook](../operations/backup-restore.md).

## User experience and maintenance

- **UX-1.** In `frontend/src/WorkspaceApp.tsx`, compare the current dataset, chart collection, filters and editing target with the last successfully persisted snapshot. Include multi-Y changes. Exclude zoom, hover and previews. Advance only the saved revision, preserving edits made during a save. Reuse `lib/useBeforeUnloadGuard.ts` and intercept navigation, dataset switches and agent-driven replacements. Offer stay, discard or send to dashboard. Test failed saves, undo to baseline, reload and popup dismissal. Roll back the in-app interceptor separately. In a separate PR add a Prism icon to `frontend/public` and reference it from `index.html`. Verify the built asset returns 200.
- **MAINT-1.** Add Ruff, Prettier and frontend lint checks to changed source files. Pin versions, exclude generated files and keep formatting separate from behavior changes. Inventory duplicate translation keys by meaning across all locales. Migrate one screen at a time to English keys with temporary aliases. Verify Korean and fallback rendering before removing aliases.
- **MAINT-2.** Protect public imports and stored run formats with tests. Extract provider transport, budget and checkpoint handling from `backend/app/agent.py` one PR at a time. Consolidate engine and connector logic only after parity tests cover nulls, time zones, decimal precision, cancellation and destination validation. Replace fixed waits with bounded state checks, preserve tests of elapsed time and allocate ephemeral browser ports. Revert a failing boundary independently.

Revisit Node LTS and Python 3.13 in a separate dependency matrix after CI recovery. Schedule the lucide-react major upgrade after visual baselines exist.
