# SQL refresh API and recovery

English · [한국어](sql-refresh-reference.ko.md)

[Refresh and retention](sql-refresh.md) · [Connection management](data-connections.md)

| Request | Operation |
| --- | --- |
| `POST /api/managed-sources` | Register connection, SQL, parameter rules, zone, name, timeout and optional interval. Existing table API remains compatible. |
| `GET /api/managed-sources` | List accessible managed sources. |
| `GET /api/managed-sources/{id}` | Retrieve version, refresh history and status. |
| `POST /api/managed-sources/{id}/refresh` | Submit a manual refresh, HTTP 202. |
| `PATCH /api/managed-sources/{id}` | Change `refresh_interval_seconds`; `null` disables scheduling. |
| `POST /api/managed-sources/{id}/release-admission` | Release a stuck reservation after verifying the original source query has ended. |

The managed source and logical dataset share an ID. Each physical version is immutable. Normal dataset listings show the logical dataset.

## Operate and recover

Cluster mode uses existing PostgreSQL metadata, queues, workers and dispatchers. Database coordination deduplicates scheduler submissions. Publication requires current worker authority and source generation. The version switch and job completion commit together. Apply migration `managed-sources-v1` with the existing migration Job before upgrading APIs, workers and dispatchers together. Older workers cannot process `managed_refresh`.

Administrators configure workspace connection/table allowlists in **Settings → Data connections**. Give aliases for the same physical database the same source concurrency group to avoid overlapping managed refreshes. Without a group the limit applies per alias. One-time imports and external queries consume separate resources.

Owners, active workspace administrators, delegates in the legacy `PRISM_MANAGED_SOURCE_ADMINS` JSON array and bootstrap administrators may request refreshes and change schedules. Workspace access, active accounts and table allowlists remain mandatory. UI actions follow `can_refresh` and `can_edit_schedule`. Releasing stuck admissions follows the existing owner/delegated/bootstrap policy. A workspace administrator role alone does not authorize this sensitive operation. Reads require workspace and connection/table access. These checks do not implement dataset ACLs or row/column security.

Lost workers, running cancellations and recognizable transport timeouts/disconnects may leave an original query running. Its reservation remains in place. Verify termination in the **source database and worker** before releasing the terminal job's admission. Drivers vary in cancellation/error reporting, so configure source-side query limits and monitoring as well. Send this body to the release endpoint:

```json
{"confirmed_source_idle": true}
```

Then refresh manually and inspect history. Creation, scheduling, start, publication, failure and recovery are audited. Old versions follow the last-N policy after reference checks. Measure extraction and storage costs before production. [Retention and recovery](../operations/retention-reporting.md) · [Incremental retention](sql-refresh.md#incremental-retention)

### Versions pinned by agent tasks

Cleanup protects `_dataset_pins` and structured references in active tasks and unexpired ledgers, including datasets discovered mid-task while waiting for input, publication or resumption. Once history expires, normal retention applies if no other references remain. This does not prevent authorized explicit deletion. Deletion and access revocation prevent reads and resumption involving the old source.

### Cost and supported sources

The pilot reduces **source SQL reads**. Consider a (watermark, key) index and unique constraint. Each changed version still reads the previous dataset and writes/profiles an entire immutable Parquet snapshot. Budget for old versions, temporary disks and operational limits. Validation, deduplication and merge use bounded memory/DuckDB spill instead of loading everything into pandas. Failed time, byte, row or temporary storage limits retain the current snapshot. Capacity for very wide or 100-million-row data needs measurement on target hardware. Verify quoted identifiers, ordering, source indexes and driver timeouts for your SQLite, PostgreSQL or approved JDBC source.

## Integer cursor registration

```json
{
  "connection": "approved-sqlite",
  "sql": "SELECT * FROM main.events",
  "name": "Append-only events",
  "incremental": {
    "mode": "append_only",
    "key": "event_id",
    "watermark": "sequence_id",
    "overlap": 100,
    "full_refresh_every": 24,
    "append_only_confirmed": true
  }
}
```

POST this to `/api/managed-sources`. POST `{"full_reconcile": true}` to the refresh endpoint for explicit reconciliation. An empty request uses the registered policy.

## Verification

The recorded November 2, 2026 run had 374 passing and 38 skipped default backend tests, and 45 passing and 8 skipped cluster tests. Skips included external infrastructure and optional browser/GPU checks. Thirteen frontend test files and the production build passed. The managed-refresh Chromium check recorded no runtime errors. Dependency deprecation and bundle-size warnings remained.

- `backend/tests/data/test_incremental_sources.py` uses SQLite to cover tied cursors, overlap, deduplication, no-op, immutability, rejection of changes/deletions, late arrivals, reconciliation, publication rollback, retry, 64-bit precision, schema changes, cursor recovery and HTTP registration/refresh. Its PostgreSQL test `test_actual_postgres_source_append_and_full_reconciliation` uses `PRISM_TEST_DATABASE_URL` and creates/drops a table. Use a dedicated test database.
- `backend/tests/data/test_managed_sources.py` covers stable IDs, pinned versions, failures, permissions, scheduling and HTTP job lookup. `backend/tests/cluster/test_managed_sources_cluster.py` checks atomic publication, cache versions, workspace isolation, cancellation, stale workers, admission recovery and races with multiple APIs, workers and dispatchers using PostgreSQL, RabbitMQ and S3-compatible storage.
- `frontend/tests/data/managedSources.test.mjs` and `frontend/tests/infrastructure/api.test.mjs` check state, versioned queries and async job responses. `frontend/tests/managed_refresh_browser.py` uses synthetic API responses for widgets, retained failures, hidden-tab polling, schedules, themes and mobile layout.
- `tools/incremental_browser.py` runs the actual React form against a synthetic API in `frontend/tests/browser/incremental.html`, checking key search, confirmation, payloads, reconciliation and mobile overflow.

Validate remote-driver timeout, query behavior and failure recovery at a representative production scale.
