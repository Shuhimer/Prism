# Dataset relationship validation

2026-11-04. Final local regression: 216 backend tests passed, 3 opt-in report-capture tests skipped; frontend tests and production build passed; 48 Markdown documents checked with no missing local links.

- Backend tests cover metadata recommendations without mutation, type/key/cycle validation, optimistic revision conflicts and workspace isolation.
- Query tests exercise Polars and DuckDB: renamed keys, composite keys, NULLs, duplicate source keys, bidirectional and multihop filtering, range/empty selections, AND conditions on the same source row, two-source intersections and same-row conditions on shared intermediate paths, table sorting/paging and full-data chart aggregation.
- Shared-view tests check opaque IDs and visible-column allowlists. Queue tests check intermediate-source references and result-cache bypass. Large-build metadata routes to the spill backend. These are not a production PostgreSQL/Kubernetes load test.
- Browser: `tools/relationships_browser.py --url URL --output DIR`, against a disposable local server. Three datasets (120 customers, 3,000 orders, 12 products), metadata recommendation review, direction editing, save/reload, title/type validation and cross-dataset filtering down to 1,000 orders. Light/dark screenshots use the actual theme button. Browser page errors must be empty.
- Existing frontend tests and build, dashboard/backend regression suites and user documentation are checked. Live PostgreSQL tests and opt-in report-capture cases require their respective environment switches; skipped cases are not counted as passed.

The browser run found and fixed a progressive Canvas disposal race during rapid linked filtering. Chart disposal now flushes an empty frame before releasing the painter; queued resize callbacks also check disposal.

![ERD editor](../images/guide/34-relationships-light.png)
![Dark editor](../images/guide/34-relationships-dark.png)
![Linked report](../images/guide/35-relationships-dashboard.png)
