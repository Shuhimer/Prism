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

<a id="복원-리허설검증-기록"></a>

## Recovery rehearsal

For a recovery rehearsal, start with an empty restore environment. Follow the backup, restore and verification commands in order and record exit codes and evidence as described in the recovery procedure.

## Continuous integration behaviour

- Pull request runs are cancelled when a newer commit is pushed; runs on `main` are never cancelled.
- The `checks` job (dependency locks, documentation links, agent API contract) always runs. Backend, frontend, cluster and browser jobs are skipped for pull requests that change only documentation (`docs/**`, `*.md`); they always run on pushes to `main` and manual runs.
- Every job has a timeout, pip and Playwright browsers are cached, and the runtime image build uses the GitHub Actions layer cache.
- `security-audit.yml` runs weekly (and on demand) with `pip-audit` and `npm audit`. Dependabot opens grouped weekly update pull requests.
- The runtime image defines a `HEALTHCHECK` against `/api/health` on port 8000 (API role).
