# Operations guide

English · [한국어](README.ko.md)

Management commands use the PostgreSQL and object storage configured for the target environment. [Documentation index](../README.md) · [Installation guide](../install/README.md)

| Task | Procedure |
| --- | --- |
| Check a deployment before serving users | [Post-install checks](../install/06-operations.md) · [Production acceptance (Korean)](production-readiness.md) |
| Inspect queued jobs, error rates and free storage | [Monitoring and storage cleanup](monitoring-gc.md) |
| Manage audit history, trash retention and report delivery | [Retention and scheduled reports](retention-reporting.md) |
| Operate AI providers and jobs | [AI operations](ai-agent.md) |
| Connect an external AI client | [MCP setup](mcp.md) · [External servers](external-mcp.md) |
| Back up PostgreSQL and object storage and rehearse recovery | [Backup and isolated restore](backup-restore.md) |

## Trace an API request

Use the response's `X-Request-ID` to find the `http.request` event in the API logs. For queued work, find the `job.submit` event and follow its `job_id` in the dispatcher and worker logs. Retries increment `attempt` and retain the original request ID. When a request reuses a job, the `job.submit` event links the new request to the existing job ID.

These events are JSON lines and include the route template, duration in milliseconds and outcome. Set `PRISM_LOG_FORMAT=legacy` on the API, dispatcher and workers to use the previous log format alongside the request ID response header. The local managed-source scheduler warns separately about workspace directory and individual workspace failures, with at most one warning per minute for each.

<a id="복원-리허설검증-기록"></a>

## Recovery rehearsal

For a recovery rehearsal, start with an empty restore environment. Follow the backup, restore and verification commands in order and record exit codes and evidence as described in the recovery procedure.

## Continuous integration behaviour

- Pull request runs are cancelled when a newer commit is pushed; runs on `main` are never cancelled.
- The `checks` job (dependency locks, documentation links, agent API contract) always runs. Backend, frontend, cluster and browser jobs are skipped for pull requests that change only documentation (`docs/**`, `*.md`); they always run on pushes to `main` and manual runs.
- Every job has a timeout, pip and Playwright browsers are cached, and the runtime image build uses the GitHub Actions layer cache.
- `security-audit.yml` runs with `Validate Prism` on pushes to `main` and dependency pull requests, and on demand. It checks every Python pin with `tools/audit_dependencies.py` and npm packages with `npm audit`.
- `backend/security-exceptions.toml` lists Python advisories accepted while no fixed release exists. Each entry needs an owner and a reason and lasts at most 30 days. The audit warns during the last seven days. It fails when an entry expires, no longer matches the locked version, no longer applies or has a fixed release. Before renewing, review the advisory and update both dates.
- No workflow runs on a timer. New advisories and expiring exceptions appear on the next push to `main`, dependency pull request or manual `security-audit.yml` run. Run it manually during quiet periods.
- `health.yml` is manual. It fails when the latest push or manual `Validate Prism` run on the current `main` commit failed.
- Dependabot opens grouped weekly update pull requests.
- The runtime image defines a `HEALTHCHECK` against `/api/health` on port 8000 (API role).
