# Navigation and data experience validation

Validated 2026-11-04 against the local application and disposable synthetic datasets. User-facing paths: [navigation](../product/navigation.md), [user guide](../product/user-guide.md), [minimal installation connections](../install/04-connectors.md).

## Adopted direction

| Area | Decision |
| --- | --- |
| Taxonomy | Data, Visualization, Analysis, Reporting. Data contains Management, Explorer, Preprocessing, and Relationship model. Visualization contains Chart builder; Reporting contains Dashboard builder. Analysis preserves backend-defined purpose categories. |
| Placement | User chooses top **or** left functional navigation; never both. Use the same destinations and active state. Hover disclosure supplements click, keyboard, and touch. |
| Library | Dataset/dashboard browsing is independently shown or hidden. A hidden library has an accessible left-edge restore handle using the same preference. Dataset lists contain no upload/add controls. |
| Management | Acquisition, connection, source deletion, and source type correction belong here. Derived datasets remain discoverable with truthful immediate-parent lineage. Type correction creates a new immutable dataset; source bytes are retained. |
| Preparation | Materialized Join/concat/pivot and workflows belong to Data preprocessing. Semantic relationship mapping remains separate and does not merge datasets. |
| Exploration | Request only the selected column. Numeric histograms and categorical proportions are both required. Show counts, coverage, denominator, Other, and missing/invalid values accurately. First-row previews must never be described as representative samples. |
| State | Layout changes preserve analytical context. Operation targets are distinct from browsing selection. Guard stale requests and preference revisions. |
| Validation | Verify navigation exclusivity, pointer/keyboard/touch behavior, library restoration, permissions, lineage truthfulness, distribution reconciliation, empty/error states, and user-guide paths. Actual test results belong in implementation reports. |

## Rejected or deferred alternatives

- Rejected: simultaneous top and left functional menus; hover-only access; settings-only library recovery; upload controls in dataset lists.
- Rejected after round 1 disagreement: treating materialized Join as a semantic relationship action.
- Rejected: implying correction overwrites source data, inventing missing lineage, or describing unavailable dependency metadata as safe deletion.
- Rejected: eager profiling of all columns or downloading full columns to the browser; treating a bounded response as proof of bounded backend computation.
- Deferred: comprehensive ancestry graph, multi-column profiling, advanced bin controls, and sophisticated cross-tool context transfer. These are not prerequisites for the requested basic management/exploration separation.
- Full-dataset profiling requires explicit backend capability and measured cost; bounded preview summaries are acceptable only with visible, accurate scope.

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
