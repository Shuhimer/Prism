# Release readiness after the roadmap review

English · [한국어](release-readiness.ko.md) · [Plan](implementation-plan.md) · [Acceptance protocol](acceptance-plan.md)

## Local checks after 51b671c

Five Chromium runs with 10,000 synthetic rows and four charts measured p95 of 1,850 ms for the first chart and 1,862 ms for all four. With five samples both values are the observed maxima. A scripted SSE test saved and reopened a six-chart dashboard with 30,000 rows and 300 columns. Repeat on dedicated hardware with the approved provider for the final candidate.

Agent result projection now lives in `agent_support/analysis_results.py`. Both engines share query admission and scalar conversion. DuckDB can interrupt active execution. Polars guarantees cancellation only while queued.

## Earlier evidence

These are implementation notes and local measurements against the `338e10b` baseline. They do not certify a production deployment. Use the exact release commit and image digests for final evidence.

## Upgrade order

1. **Check connector inventory.** The default lock upgrades FileLock, Paramiko and Pillow. [Trino](../install/04-connectors.md) is an opt-in package and image profile. The 0.341.0 profile removes the former orjson dependency. Audit it separately and verify scheduled refresh. Test SFTP pinned keys, custom S3 endpoints and any [explicit proxy](../install/reference/connector-drivers.md) on the target network.
2. **Back up and migrate.** Use the [recovery runbook](../operations/backup-restore.md). Apply PostgreSQL migrations before starting new replicas. Check `mcp-quota-v1` and `job-trace-v1` in the migration registry. Existing jobs can have null trace fields. SQLite initializes its quota table on first use.
3. **Roll out API, workers and dispatcher together.** Confirm one request ID spans HTTP, job submission, dispatch and retries. Verify [MCP limits](../operations/mcp.md) across replicas. The [metrics listener](../operations/monitoring-gc.md) and scheduled recovery require separate opt-in configuration. Keep recovery schedules suspended until a restore rehearsal passes.
4. **Check authoring and automation.** Exercise chart drafts across navigation, failed saves, concurrent edits and AI replacements. Test the model provider with approved synthetic inputs. The scripted SSE provider verifies tool execution and persistence without testing an external model.
5. **Decide on release.** Record the deployed versions, owners, failed or skipped checks, backup location, measured recovery time and acceptable data loss. Hold rollout if any required check fails. Keep the previous images and additive schema available for rollback.

## Repository controls

The stable GitHub check is `Prism merge gate`. Check documentation-only, passing code and deliberately failing test PRs before requiring it on main. The gate rejects missing, cancelled or unexpected outcomes. Unknown paths run the full suite. Only confirmed documentation changes skip product tests. Isolated frontend or backend unit test changes still run both engines and frontend checks. Nightly, manual and main runs include cluster and browser jobs.

The workspace browser job covers improvement, chart, analytics and UX scripts. The reports job covers proposal acknowledgments, agent questions and multilingual delivery. Upload only synthetic screenshot failures. Dependency changes also trigger separate security audits. Check the optional profile result independently.

Repository administrators should export the current rules, require a PR and the stable check, restrict bypass, then enable automatic deletion of merged branches. Verify using a disposable branch. Installing the workflow alone does not apply these settings.

Changed Python sources use Ruff diagnostics. UI changes use Biome checks and Prettier syntax preservation. New UI source files must also match Prettier formatting. See the [localization inventory](localization-inventory.md) before migrating another label group.

## Prior local evidence and limits at 7bc8c9d

The synthetic mixed workload used three workspaces, 120 rows per dataset, two APIs and one prefork child per queue. Each user read two grid pages, previewed two Y series, filtered a dashboard and ran descriptive statistics. The test also checked viewer permissions, workspace isolation, cancellation and queue drain.

| 16 concurrent users, seconds at p95 | 20 tasks per child | 100 tasks per child |
| --- | ---: | ---: |
| Two grid pages | 0.39 | 0.60 |
| Two chart previews | 7.14 | 1.27 |
| Dashboard filter | 0.20 | 0.50 |
| Descriptive statistics | 6.05 | 1.45 |
| Full flow with access checks | 8.12 | 2.65 |

One wave per setting is a functional sample. Both workers previously restarted during the burst. The new threshold postpones cold imports and keeps the memory-based recycle policy. Cold starts can recur. Restore `PRISM_WORKER_MAX_TASKS_PER_CHILD=20` or set `workers.interactive.maxTasksPerChild` and `workers.batch.maxTasksPerChild` to 20 in Helm. RSS recycling happens after each task and cannot stop an individual query exceeding its memory limit.

In 30 cold browser entries the upload control was ready at p95 in 1.03 s. A separate 128-row, 10,000-column browser test verified late-column chart totals and export. Both engines passed the 100,000,001-row, four-column correctness benchmark. One isolated Polars filtered join scan took 2.82 s. Repeat on deployment hardware with production-shaped data and enough samples before setting an SLA.

### Integration run on the roadmap branch

All 125 cluster tests passed with local PostgreSQL, RabbitMQ and S3-compatible storage. In a separate repeat of the 16-user wave above, all 16 flows completed with p95 of 2.39 s. The API, dispatcher and workers ran as host processes. DuckDB recorded 5,597 passes and 136 skips. After the first run exhausted disk space, the full Polars suite ran in three disjoint groups across 368 files with 5,610 passes and 125 skips.

Both container images built. The backup image passed its CLI checks. The three-container application check stopped before startup because Docker storage statistics were inaccessible and only 2.9 GiB remained in the workspace. Repeat the [image checks](../install/07-images.md) on a host where the Docker filesystem can be measured. Allow at least 8 GiB free for vfs and budget for copies of the actual image per container.

## Checks after 33f7a86

The [baseline CI run](https://github.com/Shuhimer/Prism/actions/runs/50554746529) passed non-root three-container startup and Helm validation. The new workflow still needs hosted verification.

- Default and optional Trino 0.341.0 lock audits reported no known vulnerabilities. A fresh optional environment passed compatibility checks for 154 packages. The SQLAlchemy query test uses a simulated HTTP response. Use manual Trino dispatch for a real server.
- Two three-round synthetic runs completed all 48 flows each at 16 users. Full-flow p95 was 4.50 and 4.20 seconds. Chart p95 was 2.70 and 1.82 seconds. The comparison failed the 20% relative threshold on several one- and four-user metrics. Both runs shared the worktree and resources with other tests. Repeat against a separate baseline and candidate on dedicated hardware.
