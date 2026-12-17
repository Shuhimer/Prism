# Improvement roadmap

English · [한국어](roadmap.ko.md)

The [implementation plan](implementation-plan.md) updates sequencing and identifies parallel work. See [acceptance tests](acceptance-plan.md) for release criteria.

This roadmap is based on a review of `main` at commit `32a86c5` on 2026-12-17. Each phase has an exit criterion. Start a phase when the previous one has met its criterion, unless an item is marked independent. [Developer guide](README.md)

## Current state

- CI runs again. The first successful `Validate Prism` run was on `482bd69`, and one run takes about 15 minutes.
- `main` is failing. On `32a86c5`, the polars and duckdb backend jobs fail, and the weekly `Security audit` reports vulnerable runtime dependencies.
- `main` has no branch protection. Of the 25 most recent `Validate Prism` runs on `main`, one succeeded. Many failures date from the period when the Actions budget blocked every job, but the current failure came from a commit pushed without passing CI.

## Phase 0: Restore a green `main` (days)

Exit criterion: `Validate Prism` and `Security audit` pass on `main`.

| Item | Evidence | Action |
| --- | --- | --- |
| Test helper imported across test modules | `backend/tests/ai/test_sensitive_approval.py` imports `wait_for_run` from `test_durable_agent_slices`. `backend/tests/contracts/test_architecture.py::test_reusable_test_helpers_live_outside_executable_test_modules` rejects this. | Move `wait_for_run` to `backend/tests/support/` and import it from both modules. |
| Vulnerable `filelock` | `filelock==3.32.7`: 38 advisories, fixed in 4.2.1 to 4.3.0. `pyproject.toml` caps it at `<4`. | Raise the cap and the lock to the fixed 4.x release. Run the full backend suite. |
| Vulnerable `paramiko` | `paramiko==4.0.0`: one advisory, fixed in 5.0.0. `pyproject.toml` caps it at `<5`. | Upgrade to 5.x and test the SFTP connector paths. |
| Vulnerable `orjson` | `orjson==3.13.0`: four advisories. | Upgrade to the first fixed release. |

## Phase 1: Keep `main` green (one to two weeks)

Exit criterion: no commit reaches `main` without the required checks passing.

- Protect `main`: require pull requests and the `checks`, `backend` and `frontend` status checks. A repository administrator sets this in the repository settings.
- Delete head branches automatically after merge.
- Control CI cost: run the `cluster` and `browser` jobs on pushes to `main` and on a nightly schedule. Keep the cheap `changes` and `checks` jobs on every pull request.
- Add a nightly job that runs the browser checks in `tools/` that CI does not run today. About 100 scripts exist and CI runs 7.

## Phase 2: Observability and data safety (two to four weeks)

Exit criterion: an operator can trace a failed request through the logs and see job and queue health on a dashboard.

| Item | Current state | Action |
| --- | --- | --- |
| Structured logs | No JSON logging and no request ID middleware. | Add JSON logging with a request ID that propagates to jobs. |
| Metrics | Prometheus support is a CLI textfile exporter. | Add a scrape endpoint for an internal network and ship a ServiceMonitor and alert rules based on the thresholds in `docs/operations`. |
| Silent scheduler errors | `backend/app/managed_sources.py:618` swallows exceptions without a log entry. | Log at warning level and include the workspace. |
| Backups | Backup and restore are documented but not scheduled. | Add an optional backup CronJob and a periodic restore check. |
| MCP endpoint | The endpoint is opt-in, requires a bearer token of at least 32 bytes and rejects browser origins. Cluster requests pass through the shared authentication middleware. | Add rate limits and an audit log for MCP tool calls. |

## Phase 3: User-facing reliability (four to six weeks)

Exit criterion: users do not lose edits, and connectors work behind a corporate proxy.

- **Chart builder unsaved edits:** the builder has no saved baseline, so the shared `useBeforeUnloadGuard` hook is not wired to it. Track the last sent configuration, then guard both page unload and in-app navigation.
- **Connector proxy support:** connector HTTP ignores `HTTP(S)_PROXY` (`backend/app/net_safety.py:131`) so that the connection stays pinned to the validated IP. Add an explicit proxy setting for deployments that need one, and keep IP validation on the proxy path.
- **S3 endpoint rebinding:** the endpoint is validated by DNS before the boto3 call, and boto3 resolves it again. Pin the resolved address or route S3 through the safe session.
- **Favicon:** the built UI has no icon link, so browsers request `/favicon.ico` and get a 404.

## Phase 4: Maintainability (ongoing)

Exit criterion: new and changed code is formatted and linted in CI.

- Add ruff for the backend and Prettier for the frontend. Apply them to changed files first so the history stays readable.
- Split `backend/app/agent.py` (1,627 lines) into transport, budget and checkpoint modules.
- Merge the 77 messages that exist under both a Korean and an English source key, and move new strings to one key language.
- Replace fixed waits in tests (`time.sleep` and `wait_for_timeout`, about 440 calls) with condition-based waits, and use ephemeral ports in browser scripts.
- Remove duplicated logic between the DuckDB and Polars engines and among the connector HTTP paths, so a security fix is made once.

## Deferred

- Node 25 and Python 3.13 base images: Node 25 is not an LTS release, and Python 3.13 needs a dependency compatibility check. Revisit when Node 26 LTS is available.
- `lucide-react` 1.x: a major upgrade with icon renames. Schedule it with a UI review.
