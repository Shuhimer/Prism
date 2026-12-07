# Refresh managed SQL snapshots

English · [한국어](sql-refresh.ko.md)

Managed SQL datasets publish immutable Parquet versions under a stable logical ID, so existing charts and dashboards can follow successful updates. The default is a scheduled full extraction. An append-only integer-cursor pilot supports SQLite, PostgreSQL and selected JDBC connections. For large sources measure extraction time and load, and consider an approved read-only view or replica. These are snapshot builds rather than Direct Query, CDC or continuous synchronization.

[Register a query](query-datasets.md) · [Refresh API and recovery](sql-refresh-reference.md)

## Configure a refreshable source

1. Choose a saved SQL connection, write a read-only query and define unquoted parameters such as `:dt`. Test and inspect the results.
2. Enable **Register as refreshable SQL dataset**, set the interval, then review and confirm. The dataset appears after its first successful extraction. Retry failed registrations from **Source registrations awaiting first dataset** in **Import / Connect**.
3. Use the logical dataset in charts and dashboards. **Refresh now** validates and publishes a new version.
4. New remote SQL registrations default to **60 minutes**. Set 1–43,200 minutes or leave empty for manual refresh. The API uses seconds, default 3,600, range 60 seconds to 30 days, and `null` disables scheduling. File-backed SQLite and DuckDB refresh on replacement. Existing schedules retain their settings. Queue and source load can delay execution.

Connection timeout defaults to 60 seconds, configurable at registration. Driver support for cancellation and query timeout varies.

## Consistency and freshness

Only a validated successful version becomes current. A changed column name, order or type, extraction failure, or ordinary empty full-query result keeps the previous publication. Managed extraction rejects paths that would convert Decimal/NUMERIC to float and lose precision. Unsupported types remain subject to import restrictions.

Queries, analysis jobs, joins and pivots pin inputs. A queued job keeps its selected version. Rebuild derived datasets and rerun saved analyses explicitly to use a changed parent. Each dashboard widget reads independently, so a board-wide atomic switch or cross-database transaction is not implied.

Visible ordinary screens check dataset metadata every five seconds. Version changes refresh charts and tables. Saved AI explanations show when inputs or filters no longer match. Regeneration is explicit and may incur provider charges. External shared views refresh on reload. `last_success_at` records publication; `source_as_of` is `null` and `freshness` is `unknown` when the source's latest committed change is unavailable.

## Scheduled parameters

Rules are stored with the registration and resolved against actual worker start time, once per run. A delayed job does not backfill its nominal scheduled time. Successful history records applied values, execution time and zone in `sql_execution`. Retention limits apply. Keep credentials out of parameters. [Date parameters](query-datasets.md#date-parameters-at-execution-time)

Schema validation, atomic publication and job fencing apply to each execution. Register a new dataset to change SQL; the initial API does not edit a stored definition. A replaced SQLite/DuckDB file triggers refresh without an interval. Check history and retry failed extractions.

## Diagnose schema changes

Full refresh blocks added/removed/reordered columns and type changes. Existing publications and pinned downstream results remain usable. In `schema_change` inspect detection time, job, baseline/candidate versions and `diff.added`, `removed`, `type_changed`, `order_changed`. Successful recovery clears current diagnostics but the failed history retains them.

`GET /api/managed-sources/{id}/schema-change` returns diagnostics and accessible dependent datasets and widgets. The impact list describes dependencies, and excludes retained history, trained models and ERD edges. Restore the source schema and refresh, or register a new SQL dataset and review chart connections. Failed candidates cannot be forcibly published. Local SQLite regressions cover diffs, version preservation, pinned dependent impacts, workspace isolation and diagnostic clearing.

## Append-only incremental pilot

After testing `SELECT * FROM schema.table`, select the unique key, watermark, overlap and full reconciliation interval, then confirm unique keys and append-only semantics. Registration checks declared column types with a zero-row metadata query. First execution checks uniqueness and missing keys.

- Both keys must be nonnull, signed integers up to 64 bits. Dates, timestamps, floats, decimal and string cursors are unsupported. Use a sequence or a defined integer time unit.
- Only all columns from one registered table are supported. No filters, joins, grouping, limits, aliases, parameters or expressions. Existing table permissions still apply.
- The first extraction is full. Each subsequent query includes values **at or above** the previous watermark minus the overlap. Reconcile by key. New keys tied at the watermark and late arrivals within overlap are included. The cursor is the greatest (watermark, key) in sort order, represented as decimal strings in the API for precision. An extraction limit cannot publish a partial batch.
- Duplicate/missing keys, changed existing rows and missing old keys within the scanned range cause failure. The old cursor and version stay current.
- Changes outside overlap can escape an incremental scan. By default run full reconciliation after 24 incremental refreshes, or trigger it from history. It finds late additions and checks for changes/deletions. Use a new full-refresh registration for mutable data.
- Version publication and cursor advancement share a transaction and generation/job ownership checks. Failures, rollbacks and stale completions cannot advance the cursor. With no additions and no retention changes only history is written. Restoring an old version restores its cursor; a version without a cursor triggers full reconciliation next time.

History identifies full versus incremental runs, extracted rows and additions. Select mode on new registrations. Existing full-refresh datasets retain their mode.

## Incremental retention

Specify a maximum row count, a retention period and time column, or both. With both, filter by period first, then retain the newest N by watermark and unique key. The UI defaults to 1,000,000 rows. Older registrations without retention keep the server's existing cumulative cap.

Each refresh expires rows relative to current time. Full expiry publishes zero rows and preserves columns. Retention does not rewind the cursor, resurrect expired rows on reconciliation or delete from the source. Earlier snapshots follow asset retention. Use a valid nonnull date/time or supported timestamp string while keeping cursor columns integer. Changes to keys already outside the retained range may not be detected.

Initial extraction and full reconciliation can still read the entire source and are subject to row, byte and time limits. Changed versions are still written as full snapshots. Measure extraction and retained file costs separately. [Data connections](data-connections.md)
