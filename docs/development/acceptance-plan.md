# Release acceptance plan

English · [한국어](acceptance-plan.ko.md) · [Implementation plan](implementation-plan.md) · [Testing](testing.md)

These are proposed release checks. The commands exercise existing coverage. Additional scenarios below require new fixtures or manual review. From a Git checkout run `make setup PYTHON=python3.12` with Node 22 and follow the [browser setup](browser-testing.md). Use synthetic inputs and disposable infrastructure.

## Pull requests

Reproduce the helper import failure on the baseline. After CI-1, require the architecture suite and both engines to pass. Compare skip lists with the baseline. Run pip-audit from an isolated audit environment. A pending upstream fix remains open.

```bash
.venv/bin/python -m pytest -q backend/tests/contracts/test_architecture.py
DATA_VIZ_EXECUTION_ENGINE=polars POLARS_MAX_THREADS=2 make check
DATA_VIZ_EXECUTION_ENGINE=duckdb POLARS_MAX_THREADS=2 make test-backend
.venv/bin/python -m pip check
pip-audit -r backend/requirements-runtime.lock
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

Run the cluster suite on dedicated Docker infrastructure. Extend the existing migration fixture with previous-release SQLite and PostgreSQL + S3 snapshots. Verify ownership, schedules, model signatures, links and hashes after restart. Reject nonempty restore targets. Agree on maximum data loss and recovery duration before rehearsal and record actuals. Save reports before `make cluster-down`, which removes test volumes.

```bash
make cluster-up
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PRISM_RUN_MIXED_LOAD_TESTS=1 PRISM_MIXED_LOAD_REPORT=/tmp/prism-mixed.json PRISM_BROWSER_TESTS=1 PRISM_LOAD_REPORT=/tmp/prism-cluster-load.json .venv/bin/python -m pytest -q backend/tests/cluster
```

### 5. Agent behavior

Require all self-test cases to pass twice. Verify a sparse 30,000 × 300 dataset through clarification, column selection and dashboard creation. Add interruption, compaction and duplicate approval scenarios. Require no repeated writes. Keep live provider testing opt-in and report it separately.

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

Use a Git checkout and a new private directory per candidate. Run the existing commands above against the candidate. Save the following files there. Keep raw evidence away from publicly downloadable artifacts.

| File | Source |
| --- | --- |
| `image-smoke.json` | CI cluster diagnostics or the smoke receipt in `.cluster-local`. Build with the OCI revision label in the [image guide](../install/07-images.md). |
| `mixed-load.json` | Set `PRISM_MIXED_LOAD_REPORT` to this path. `PRISM_MIXED_LOAD_ROUNDS` defaults to 3. |
| `recovery.json` | Single JSON record from `backup_restore.py rehearse` against a verified empty recovery destination |
| `workspace.json` | Standard output of `workspace_load_browser.py frontend/dist --samples 30 --verify` |
| `agent.json` | Standard output of `agent_quality.py --self-test --repeat 2` |
| `provider.json` | Optional output of `agent_quality.py --live` with approved synthetic inputs. Add `--require-live` to require it. |
| `benchmark-polars.json`, `benchmark-duckdb.json` | `large_scale.py --report` outputs from both engines at 100,000,001 rows or more |

Set `EVIDENCE`, `BASELINE` and the two time limits first. Use identical hardware and workloads. The 20% relative and three-second absolute limits below are example review thresholds. Run both checks. The evidence command validates the image ID and revision against the receipt. Other files must be collected from that same run by the operator. Snapshot age and rehearsal duration do not measure service-level RPO or RTO.

```bash
python tools/load_regression.py "$BASELINE/mixed-load.json" "$EVIDENCE/mixed-load.json" \
  --max-regression-percent 20 --max-operation-p95-seconds 3
python tools/release_evidence.py "$EVIDENCE" --commit "$(git rev-parse HEAD)" \
  --image-id "$(docker image inspect --format '{{.Id}}' "$CANDIDATE")" \
  --max-rehearsal-seconds "$RESTORE_LIMIT" --max-snapshot-age-seconds "$AGE_LIMIT"
```

Use the local Docker image ID for the smoke receipt and registry manifest digest for deployment. Record the owner, independent checks, skips, rollback and approval separately. Hold release if either command fails.
