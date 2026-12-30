# Release acceptance plan

English · [한국어](acceptance-plan.ko.md) · [Implementation plan](implementation-plan.md) · [Testing](testing.md)

Use these release checks with synthetic inputs and disposable infrastructure. Some scenarios require representative fixtures and operator review. From a Git checkout run `make setup PYTHON=python3.12` with Node 26 and follow the [browser setup](browser-testing.md).

## Pull requests

Reproduce the helper import failure on the baseline. After CI-1, require the architecture suite and both engines to pass. Compare skip lists with the baseline. Run pip-audit from an isolated audit environment. A pending upstream fix remains open.

```bash
.venv/bin/python -m pytest -q backend/tests/contracts/test_architecture.py
DATA_VIZ_EXECUTION_ENGINE=polars POLARS_MAX_THREADS=2 make check
DATA_VIZ_EXECUTION_ENGINE=duckdb POLARS_MAX_THREADS=2 make test-backend
.venv/bin/python -m pip check
python tools/audit_dependencies.py backend/requirements-runtime.lock
npm --prefix frontend audit --omit=dev --audit-level=high
```

## Candidate checks

### 1. Interaction latency

Compare baseline and candidate on identical hardware, resource limits, browser and seed. Separate cold and warm runs. Record at least 30 observations per scenario for p50 and p95, request count, bytes and peak memory. Target visible feedback within 100 ms and p95 within 3 s for the first useful result on representative interactive queries. For long jobs measure status within 3 s and completion separately. See [response time](../operations/response-time.md).

```bash
npm --prefix frontend run build
.venv/bin/python tools/chart_draft_browser.py
.venv/bin/python tools/workspace_load_browser.py frontend/dist --samples 30 --verify
.venv/bin/python tools/performance_review_browser.py --dist frontend/dist --output /tmp/prism-performance-ui --optimized
```

### 2. Data shape and correctness

Test 128 rows × 10,000 columns in the browser and 100,000,001 rows × 4 columns separately on sized infrastructure. Repeat the tall test with DuckDB. Verify late-column selection, chart totals, CSV parity and row counts. Add a mixed wide workload up to the declared memory budget and record the largest successful shape. Never extrapolate to 100 million rows × 10,000 columns.

```bash
.venv/bin/python tools/wide_chart_browser.py --output /tmp/prism-wide-chart
PYTHONPATH=backend .venv/bin/python backend/benchmarks/large_scale.py --engine polars --rows 100000001 --report /tmp/prism-tall.json
```

### 3. Concurrent work

Start with one identity. Then add separate accounts in three workspaces at 1, 4 and 16 concurrent users. Mix grid scrolling, multi-Y charts, dashboard filters and analysis. Compare with single-user results. Require no silent sampling, cross-user cache leaks, OOM kills or unexpected restarts. Verify cancellation releases worker capacity and the queue drains.

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python backend/benchmarks/http_wide.py --rows 30000 --columns 300 --users 4 16 --rounds 2 --report /tmp/prism-http-wide.json
```

### 4. Upgrade and restore

Run the cluster suite on dedicated Docker infrastructure. Rehearse upgrades with representative SQLite and PostgreSQL + S3 snapshots from the previous release. Verify ownership, schedules, model signatures, links and hashes after restart. Reject nonempty restore targets. Agree on maximum data loss and recovery duration before rehearsal and record actuals. Save reports before `make cluster-down`, which removes test volumes.

```bash
make cluster-up
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PRISM_RUN_MIXED_LOAD_TESTS=1 PRISM_MIXED_LOAD_REPORT=/tmp/prism-mixed.json PRISM_BROWSER_TESTS=1 PRISM_LOAD_REPORT=/tmp/prism-cluster-load.json .venv/bin/python -m pytest -q backend/tests/cluster
```

### 5. Agent behavior

Require all self-test cases to pass twice. Verify a sparse 30,000 × 300 dataset through clarification, column selection and dashboard creation. Add interruption, compaction and duplicate approval scenarios. Require no repeated writes. Require the live check when enabling a provider in the target environment. Use an explicit scope skip for a release without a provider.

```bash
.venv/bin/python tools/agent_quality.py --self-test --repeat 2
.venv/bin/python tools/agent_questions_browser.py --all-analysis-columns --report-charts 6 --output /tmp/prism-agent-report
```

### 6. Authorization

Exercise UI, API, agent and MCP as owner, viewer, revoked member and unrelated user. Verify allowed reads, denied mutations and fresh authorization after revocation between preview and execution. Require zero side effects on denial and no secrets in logs. Repeat quota checks across two pods.

### 7. Visual review

Capture English and Korean desktop views in light and dark at 100%, 80% and 67%. Check upload, exploration, preparation, chart editing, analysis, dashboard and docked chat. Compare empty, busy, error and populated states. Reject clipped controls, obscured results, focus loss or discarded edits after a failed save.

## Release decision

Attach the commit, image digests, environment, sanitized reports, skipped checks and rollback owner to the release record. Hold release for missing required evidence, failed audits, data loss, unauthorized access or unmet budgets. After a fix rerun affected checks on the new candidate. For rollback verify schema compatibility before restoring prior images. Rehearse data recovery separately.

## Candidate evidence check

Use clean checkouts of the baseline and candidate, a fresh private directory per revision, and identical dedicated hardware, runtime limits, browser, seed and workload settings. Agree on the recovery and load limits and connector scope before testing. Pull the candidate by its registry manifest digest and use that same immutable reference for the image smoke and isolated rollout. The fixture-based cluster suite starts processes from the checkout. Follow it with the rollout checks against the pinned image on the target platform.

Independently select and record the approved baseline commit and image ID and the previous release digest before collecting evidence. The baseline may be a different release from the rollback target. Verify the previous-release snapshots and rollback image correspond to that approved digest. Set absolute paths for `EVIDENCE` and `BASELINE`. Set `CANDIDATE` to the pulled `repository@sha256:…` reference, `PREVIOUS_DIGEST` to the approved rollback image manifest digest, and `BASE_COMMIT` and `BASE_IMAGE_ID` to the baseline commit and local Docker image ID. Set `TEST_ENVIRONMENT` to an opaque identifier for the common load environment and keep its configuration with the private run record. Set `RESTORE_LIMIT` and `AGE_LIMIT` in seconds, and `REGRESSION_LIMIT`, `FLOW_LIMIT`, and `OPERATION_LIMIT` to the approved percentage and absolute budgets. Keep raw reports and evidence references private.

### Capture the reports

Run the mixed-load test once in the baseline checkout with `PRISM_MIXED_LOAD_REPORT="$BASELINE/mixed-load.json"` and once in the candidate checkout with the path below. Use the same harness, with at least three rounds each, and start disposable services with `make cluster-up` in each environment.

```bash
umask 077
mkdir -p "$EVIDENCE" "$BASELINE"
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_MIXED_LOAD_TESTS=1 PRISM_MIXED_LOAD_ROUNDS=3 \
  PRISM_MIXED_LOAD_REPORT="$EVIDENCE/mixed-load.json" .venv/bin/python -m pytest -q \
  backend/tests/cluster/test_release_load.py::test_release_mixed_user_concurrency

.venv/bin/python tools/image_smoke.py --image "$CANDIDATE" &&
  cp .cluster-local/image-smoke.json "$EVIDENCE/image-smoke.json"
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest -q --junitxml="$EVIDENCE/cluster.xml" \
  backend/tests/cluster/test_migration_upgrade.py::test_v1_upgrade_is_repeatable_and_preserves_boards \
  backend/tests/cluster/test_cluster.py::test_worker_death_recovers_without_duplicate_dataset \
  backend/tests/cluster/test_cluster.py::test_broker_outage_keeps_accepted_job \
  backend/tests/cluster/test_cache_scheduling.py::test_request_trace_survives_dispatch_and_worker_retry \
  backend/tests/cluster/test_accounts_cluster.py::test_accounts_cross_pod_permissions_and_suspended_jobs \
  backend/tests/cluster/test_mcp_quota.py::test_mcp_quota_is_atomic_and_isolated_across_replicas

.venv/bin/python tools/workspace_load_browser.py frontend/dist --samples 30 --verify > "$EVIDENCE/workspace.json"
.venv/bin/python tools/agent_quality.py --self-test --repeat 2 > "$EVIDENCE/agent.json"
for engine in polars duckdb; do
  PYTHONPATH=backend .venv/bin/python backend/benchmarks/large_scale.py \
    --engine "$engine" --rows 100000001 --report "$EVIDENCE/benchmark-$engine.json"
done
```

Build `frontend/dist` from the candidate before measuring the workspace. In a shell configured for the empty isolated restore destination and recovered keys, run the following against the verified archive from the [recovery runbook](../operations/backup-restore.md). Use representative objects, data references, grants and signed models. Include saved credentials for configured integrations.

```bash
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py rehearse "$SNAPSHOT" \
  --confirm-empty-target > "$EVIDENCE/recovery.json"
```

When enabling a provider, set the approved endpoint, API key and model using the private `PRISM_AGENT_EVAL_*` environment variables and run with approved synthetic inputs. When releasing the Trino profile, use the audited Trino profile environment and a disposable Docker host for the live service test. Include its dependency audit and target scheduled refresh in the operational record.

```bash
.venv/bin/python tools/agent_quality.py --live > "$EVIDENCE/provider.json"
PRISM_RUN_LOCAL_SERVICES=1 PYTHONPATH=backend .trino/bin/python -m pytest -q \
  --junitxml="$EVIDENCE/trino.xml" 'backend/tests/local_services/test_sql.py::test_sql_database_roundtrip[trino]'
```

### Record operator checks

Save `operations.json` with an `owners` object keyed by `release`, `qa`, `operations` and `rollback`, and a `checks` object keyed by the checks below. Give each check a `status`, `owner` and private `evidence_ref`. For example, a passed entry is `{"status":"passed","owner":"qa-team","evidence_ref":"run-1049"}`. Use opaque IDs for references and individual or team identifiers for owners. Keep reports at those references.

| Check | Evidence for a pass |
| --- | --- |
| `dependency-audits` | Candidate Python and npm audit outcomes from the required release checks. |
| `previous-release-migration` | Upgrade representative SQLite and PostgreSQL + S3 snapshots from the approved previous release. Add its `previous_image_digest`. Verify repeatability, ownership, schedules, links, signed models and data after restart. |
| `cross-replica-tracing` | Apply migrations before starting the pinned API, workers and dispatcher. Follow one request ID through submission, dispatch and a real retry across replicas. Verify only one result was published and inspect sanitized logs. |
| `restored-application` | On the verified isolated restore, check representative data reads, export, signed-model inference and allowed and denied board access. Keep traffic closed during rehearsal. |
| `rollback` | Rehearse the approved prior image against the upgraded schema, or restore a compatible recovery point and then rehearse it. Add `previous_image_digest` and `method` with `image-rollback` or `restore-and-rollback`. |
| `access` | Run the role and revocation matrix above across UI, API, agent and MCP. Confirm zero denied side effects, cross-replica quotas and sanitized logs. |
| `visual-review` | Record the English and Korean visual matrix and review outcomes. |
| `database-postgresql` | Validate the target PostgreSQL connection, trusted TLS, migrations, readiness and representative reads/writes with the intended roles. |
| `database-<driver>` | Add one for each extra production database driver. Exercise actual target auth/TLS, query preview, registration, dataset reads and refresh where supported. |
| `provider` | If in scope, record review of the configured provider run and attach `provider.json`. |
| `trino` | If in scope, record the candidate profile audit and scheduled refresh outcome and attach `trino.xml` from the real server round trip. |

For a provider or Trino outside the approved scope, use `"status":"skipped"` and `"reason":"outside-release-scope"` with an owner and a reference to the scope decision. Required checks must pass. Keep failed and blocked results in the private record.

### Bind and decide

Create each manifest after collecting reports from its checkout and environment. The candidate manifest binds the commit, local image ID and registry manifest digest to the SHA-256 of each report. The baseline manifest binds the mixed-load report to its independently identified baseline. The manifest records operator provenance and lets the checker detect replaced report bytes. It does not prove that a report was produced by the named image or that the local image ID corresponds to the registry digest. Verify those associations from the pull and deployment records independently. Keep the manifests with the original reports.

```bash
COMMIT="$(git rev-parse HEAD)"
IMAGE_DIGEST="${CANDIDATE##*@}"
IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$CANDIDATE")"
python tools/release_evidence.py manifest "$BASELINE" --baseline --commit "$BASE_COMMIT" \
  --image-id "$BASE_IMAGE_ID" --environment "$TEST_ENVIRONMENT" > "$BASELINE/manifest.json"
python tools/release_evidence.py manifest "$EVIDENCE" --commit "$COMMIT" --image-id "$IMAGE_ID" \
  --image-digest "$IMAGE_DIGEST" --environment "$TEST_ENVIRONMENT" > "$EVIDENCE/manifest.json"

python tools/release_evidence.py "$EVIDENCE" --baseline "$BASELINE" \
  --baseline-commit "$BASE_COMMIT" --baseline-image-id "$BASE_IMAGE_ID" \
  --commit "$COMMIT" --image-id "$IMAGE_ID" --image-digest "$IMAGE_DIGEST" \
  --previous-image-digest "$PREVIOUS_DIGEST" --max-rehearsal-seconds "$RESTORE_LIMIT" \
  --max-snapshot-age-seconds "$AGE_LIMIT" --max-regression-percent "$REGRESSION_LIMIT" \
  --max-flow-p95-seconds "$FLOW_LIMIT" --max-operation-p95-seconds "$OPERATION_LIMIT" \
  > "$EVIDENCE/decision.json"
```

Add `--require-live` or `--require-trino` for each enabled feature and repeat `--database-driver DRIVER` for every extra production database driver. For example, use `--database-driver mysql` for the `database-mysql` check. The decision recomputes the baseline comparison for all 15 p95 measurements using both absolute ceilings and the relative regression limit. Hold release on a nonzero exit or an incomplete decision. Snapshot age and rehearsal duration measure the archive and tool run. The production recovery objectives also depend on the time to restore service and the data loss observed in the exercise.
