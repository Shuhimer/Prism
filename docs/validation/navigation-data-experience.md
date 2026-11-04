# Navigation and data experience validation

Validated 2026-11-04 against the local application and disposable synthetic datasets. Design decisions and all 100 specialist contributions: [review record](../research/navigation-debate.md). User-facing paths: [navigation](../product/navigation.md), [user guide](../product/user-guide.md), [minimal installation connections](../install/01-local.md#최소-설치에-dbs3-연결-추가).

## Checks completed

- Backend: 160 passed, 4 opt-in Python container checks skipped across accounts, agent tools, dataset catalog, distribution, preparation, dataset service, managed sources and connectors.
- Frontend: 25 test files passed. Distribution accounting, immutable management classification, bounded catalog pages and async stale-result suppression are covered. API cancellation was additionally checked for both chart and distribution jobs.
- Production TypeScript/Vite build passed; existing large bundle advisory remains.
- `tools/navigation_browser.py`: exclusive top/left navigation, independent library preference, hover/click/keyboard, Escape, repeated-click dismissal, pointer leave while keyboard-focused, hidden-library resource access, single-click edge restore, persistence and mobile bounds.
- `tools/sidebar_library_browser.py`: 250 datasets/200 dashboards with bounded DOM, search/sort, last-item access, keyboard tabs and desktop/mobile sizing. No data upload/add controls remain in the dataset list.
- `tools/data_experience_browser.py`: real 4,800-row upload, correction-derived lineage, source-only actions, parent navigation, correction preview, source/preparation split, numeric/categorical summaries, virtual values table and light/dark captures. Connector-empty state and a **mock catalog containing only MySQL** validate discoverability; this does not demonstrate an external MySQL connection.
- `tools/relationships_browser.py`: three real datasets, recommendations, relationship persistence and dashboard cross-filter from 3,000 to 1,000 orders, reset and captures. Seven dashboard widgets are populated.

## Distribution contract and limits

Only the selected column is requested, with up to 1,000 first rows. It is not a random sample. Full coverage is claimed only when the known row total equals the observed count. Numeric bins reconcile finite values; missing/invalid values are reported separately. Category percentages use all observed rows, with an explicit Other bucket. Local materialized files use a Polars projection/head; local virtual sources and all cluster requests run through jobs. Remote staging and virtual joins can perform more work than the returned 1,000 rows, under the existing worker limits. Abort cancels queued/running distribution requests and stale selections do not overwrite the current display.

Cluster dispatch, account refusal and immutable pins are covered by focused tests; no live Kubernetes cluster, external DB credentials, SMTP delivery or isolated Python runner was provisioned for this change. At this validation revision, connectors were environment-configured. The subsequent [admin connection and UX update](admin-connections-ux.md) adds persistent administrator UI configuration.
