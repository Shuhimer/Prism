# Dataset relationships and cross-dataset filtering

The workspace has one versioned relationship graph, independent of physical Join/pivot datasets. `features/relationships/{schemas,service,execution,api}.py` owns validation, persistence, metadata suggestions and query planning. The frontend `features/relationships` owns the ERD editor and direction-aware reachability; chart/table widgets use the common query boundary.

## Persistence and validation

`prism_relationship_models` stores workspace, revision, JSON graph, updater and timestamp through the existing local/cluster account connection. SQLite initializes idempotently; PostgreSQL applies `dataset-relationships-v1`. PUT requires an exact revision and validates dataset visibility, scalar key types, unique key mappings and graph topology. Key types must match exactly; no lossy implicit casting. Active relationships form an undirected forest with paths up to 12 links. Cardinality labels are descriptive; they do not enforce uniqueness.

Recommendations use stored column names, qualified aliases, types and unique/missing/range metadata, never raw rows or provider calls. Explicit key inspection separately returns bounded aggregate evidence. [Workspace relationship intelligence](workspace-intelligence.md) connects all-workspace discovery and saved paths to version-pinned analysis preparation. They are advisory and must pass the same save validation. `dataset_relationships` and `recommend_relationships` are read-only agent tools.

## Query contract

ChartConfig and TableQuery accept `related_filters: [{dataset_id, filters: CrossFilter[]}]` and `relationship_revision`. The server resolves paths from the saved graph; clients cannot supply join expressions, raw SQL or alternate routes. Shared views translate opaque IDs back to visible, persisted widget dataset IDs and validate filter columns/operators against the board allowlist.

A request-local context wraps only the root query source. Each source dataset's conditions combine on the same row, then semijoins propagate the matched keys along the directed path. Shared path segments are merged before propagation so conditions meeting at an intermediate dataset must match the same intermediate row. Independent branches intersect at their destination. Multi-key matching excludes NULLs and preserves target multiplicity. There is no key enumeration/truncation into a browser-side IN list. Projections and filtering remain lazy. Metadata row-count shortcuts are disabled for relation-filtered queries.

Polars is used for eligible plans; large relationship build sides (>1 million rows) and unsafe virtual-source plans use the existing memory/disk-limited DuckDB fallback. Existing workers, semaphores, timeout, upload/storage permissions and ECharts rendering are reused. Query results remain viewport/aggregation bounded. This does not claim unlimited join memory or validated 100-million-row performance.

## Concurrency and safety

Queued queries include all source/intermediate dataset references before version pin capture. Worker authorization rechecks them. A changed graph revision fails rather than silently executing another relationship plan. Relation queries bypass the ordinary single-dataset result cache. The dashboard refreshes graph metadata every 30 seconds and listens for saves in the current tab; source-version changes invalidate relation-filtered widgets. Shared reports refresh the sanitized graph routes with the board.

Deletion or schema drift invalidates the affected relationship at query time. The editor can remove unavailable nodes and their edges. Relation removal does not delete source datasets. Snapshot analysis/AI widgets do not automatically recompute and are excluded from the new query propagation path.

The validation suite covers both engines, compound keys, duplicate keys, range/empty results, multiple sources, same-source AND semantics, direction/path constraints, optimistic conflicts, shared allowlists and queue/cache behavior. See [validation](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/dataset-relationships.md).
