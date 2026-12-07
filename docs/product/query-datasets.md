# Register datasets from a connection

English · [한국어](query-datasets.ko.md)

[Connection administration](data-connections.md) · [SQL refresh](sql-refresh.md)

Open **Data → Data management → Import / Connect → Data connections**. Choose a connection registered by an administrator. SQL databases require a successful query preview. REST and object storage use an approved resource or path.

## Test and register SQL

Wide screens place the table browser and editor side by side. Zooming out opens more room for preview columns. Narrow screens stack the steps. Only read-only SELECT queries on allowed tables are supported.

1. Select a saved connection. The name identifies its database type.
2. Search or page through **Available tables**. The insert icon replaces the table in the starter SELECT or inserts a name at the cursor in custom SQL. Identifiers use the driver's quoting rules.
3. Enter SQL, for example `SELECT * FROM public.orders WHERE order_date >= :dt ORDER BY order_id`. Bind values with unquoted `:name`; parameters cannot stand in for identifiers.
4. Set each parameter's value, type and time zone. For the example, use a `date` named `dt` with value `2026-01-01`. Click **Test SQL**. No dataset is created at this stage.
5. Review the values and up to 100 preview rows. Change SQL, parameters, zone, timeout or connection revision and test again. Changing only the output name does not invalidate the preview. Empty or failed previews cannot be registered. If another administrator edits the connection, refresh its revision and retest.
6. Choose a valid name, refresh settings and, for incremental builds, keys, retention and confirmation. Open **Review registration** to inspect name, connection, mode, SQL and test values. Return with Edit or Escape. **Confirm and register** runs the full query and resolves dates again. Open the created dataset to explore the result.

### Registration options and first build

New remote SQL datasets default to a refresh every **60 minutes**. Set an integer interval of 1–43,200 minutes or clear it for manual refresh. Existing schedules retain their configuration. SQLite and DuckDB upload-backed connections refresh on file replacement. Clear **Register as refreshable SQL dataset** for a fixed snapshot. Storage, REST and lake sources use their object/resource selectors.

Use `YYYY-MM-DD` for dates, `YYYY-MM-DDTHH:mm:ss` for timestamps and `true`/`false` for Booleans. Invalid typed parameters or time zones disable testing and show the reason. Hidden scheduling settings do not prevent testing a snapshot or file database.

If a first build fails, confirm again in the same open form to reuse its registration ID. If a scheduled first build started first, wait for its job or reuse its completed result. A failed result lookup retries the lookup only. Closing or refreshing the screen loses this recovery context. Check existing registrations and builds before submitting again.

## REST and storage

Select a REST connection and an allowed **API resource**. Enter the output name and an integer timeout from 1 to 3,600 seconds, then import. Inspect resulting rows and columns before opening the dataset. This panel has no live REST preview. Ask the administrator to allow a resource if none are listed. Retry a failed connection-list request. For object storage enter a key relative to the allowed path.

## Date parameters at execution time

```sql
SELECT order_date, region, SUM(revenue) AS revenue
FROM public.orders
WHERE order_date >= :dt_start AND order_date < :dt_end
GROUP BY order_date, region
```

For yesterday, use execution date with day offsets −1 and 0. The parameter time zone defaults to your display zone and is saved on the dataset. Rules evaluate again for each scheduled execution.

| Value source | Examples |
| --- | --- |
| Fixed | Text, integer, number, Boolean, date or timestamp |
| Execution date/time | Start of the local day or current time, optionally shifted by days |
| Relative expression | `today`, `today - 10d`, `now`, `now - 1h`, `now - 30m + 10s`, `today + 1w` |

Supported units are integer weeks (`w`), days (`d`), hours (`h`), minutes (`m`) and seconds (`s`). Up to 16 operations and an aggregate absolute offset of 36,600 days are allowed. Invalid expressions block testing and registration. Choose **Relative date / time** to evaluate an expression. Fixed text is passed literally.

Week/day shifts use the local calendar. Hour/minute/second shifts use elapsed time across daylight-saving changes. `today` with day/week shifts yields a date. `now` or sub-day offsets yield a timestamp. Choose a native type, ISO string, `YYYYMMDD` or `YYYYMMDDHHmmss` to match the source. Native timestamps use local wall time without a zone; ISO timestamp strings include the UTC offset. Testing, registration and scheduled builds each resolve the stored expression at execution time.

## Incremental keys and retention

The incremental pilot supports single-table `SELECT *` on SQLite, PostgreSQL and JDBC. Use full refresh for WHERE, joins and parameterized SQL. Choose **Extract appended rows with an integer cursor** and configure:

- **Unique append-only key** identifies each row and detects duplicates and changes.
- **Integer watermark** identifies new rows and may equal the unique key.
- **Maximum retained rows** keeps the newest N by descending watermark, then descending key. New UI registrations default to 1,000,000 rows.
- **Retention period (days)** keeps the last N × 24 hours using a date/time, ISO or `YYYYMMDD[HHmmss]` column. A missing or invalid timestamp fails safely and retains the published version. Use either limit or both; time retention runs first.

Choose nonnull signed integer cursor columns on an append-only source with unique keys. A source-side index on (watermark, unique key) helps, but Prism does not create it. The retention zone interprets naive timestamps. Explicit offsets take precedence. Retention affects the published dataset, not the source DB. Expired rows drop on the next refresh even with no arrivals. All rows expiring publishes a zero-row version with schema intact. History shows additions, exclusions and retained counts. Older snapshots use the asset retention policy.
