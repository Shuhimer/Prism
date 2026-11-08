# C08 central backend validation

Status: central source/tests frozen. Public Gantt/agglomerative enum/catalog/dispatch publication occurred only after both standalone MODULE_READY/import/compile/science signals and the already-cleared C07 UI gate. No commit/staging, locales, root-owned docs, dependencies, extra agents or protected user-file edits.

## Execution contracts

Agglomerative uses the ordinary bounded numeric-service path, separate from categorical and ordered registries. Pure `agglomerative_policy.options/budget/validate` enforces1–20 features, separate1–20 cluster parameter, fixed standard scaling, valid linkage/metric combinations and unsupported-workflow rejection. Ward requires Euclidean; module preprocessing checks cosine centered zero vectors without silently deleting them. Two observations and one-cluster/constant Euclidean baselines remain valid. SQL scenarios/persistence/tuning reject before saved-scenario shortcuts. Stale target/group/order extras do not constrain complete observations or projections.

Maximum selected fitting input is2000 rows with N²D≤100M and conservative distance/cohort storage proxy16N²+8ND≤64MiB. These proxies are neither RSS nor wall-time guarantees. Actual temporary10-combination N2000/D20 full-tree/distance observations are in `compute-agglomerative-cost-probe.json`: .0767–.2880s; process peak188672–220432KiB includes scientific imports; additional high-water after generated standardized cohort1160–32608KiB. SQL/selection/network and pathological inputs are excluded; this is not an SLA or100M-row validation.

Only agglomerative uses h.seed for uniform source-cohort sampling. Optional Selection.sampling_seed defaults42, preserving all original methods' fixed seed behavior. Same-seed/different-seed SQL and frame tests confirm applied receipts. Deterministic linkage receives no random_state. Source/eligible/excluded-invalid counts overwrite selected-frame model counts during annotation; direct-frame module counts remain local and correct. Preflight uses the same bounded selected complete cohort and serializes only no-fit validate_cohort.summary, never matrices/scalers or a fitted tree. Public/Agent privacy work is owned separately by mining.

Gantt uses typed x=start/y=end, group=task, optional resource column, full2000 intervals, native-time membership selectors and no overlap brush. Same-column milestones and full duplicate lanes remain valid. Numeric-Y validation is bypassed only for this chart; no implicit bucket/latest/random task subset is introduced. All four selectable roles use existing `in`, without extending schema/operators/permissions.

## Temporal filter replay finding and fix

Actual shared-fixture replay found DuckDB native timestamp CAST VARCHAR labels differed from Polars string formatting, returning0 rows when a Gantt selection was replayed into a legacy chart. Coordinator authorized a narrow temporal-IN chart delegation through the existing SQL backend and the necessary shared Polars filter repair for tables/relationships.

`polars_engine._temporal_membership` parses only bounded caller filter tokens (≤200 per condition) in a constant-only parameterized DuckDB query, validates the exact canonical SQL string and compares native integer ticks in the lazy Polars plan. No source rows enter that conversion, no Python microsecond datetime parser is used, and finer-than-source tokens cannot silently truncate into matching rows. DATE uses day ticks; timestamp native units/timezone semantics are retained. Ordinary numeric/text/range fast paths are unchanged. SQL canonical membership is preserved rather than widening arbitrary alternative timestamp spellings.

## Verification

- New pure policy/seed and central integration: **8 passed in6.09s**. Includes minN2/constant baseline, no-fit preflight, cosine rejection, early saved-scenario guard, stale extras, truthful original source/exclusions and actual1M-row SQL source→2000-row-only numeric-service collection.
- Shared all-method valid/invalid/API→board and Gantt typed-time/chart fixtures: **11 passed in5.77s** after the replay fix. Existing assertions retained, no skips.
- New replay cases: **4 passed in4.59s**. Actual execution.query returns `engine=polars`; native ns duplicate tuple selects2 rows, adjacent singleton1. Also checks DATE/NY effective UTC, differently supplied source offsets denoting one instant, null/invalid tokens and no finer-to-coarser false match.
- Relevant full adaptive/catalog/candidate/table/dashboard-table/relationship suites plus new policy/integration/replay checks: **199 passed in35.33s**. Broadened because the newly found defect required shared Polars filtering changes; no unchanged broad suite was repeated afterward.
- Visual owner's final12 network-enabled scientific/HTTP checks passed6.72s, including Gantt→legacy Polars bar. Mining independently verified actual shared table HTTP ns duplicate2/single1.
- Python compile and `git diff --check` passed. TestClient/HTTP checks used authorized network-enabled execution.

## Frozen ownership

Sources: `backend/app/{analysis.py,sql_analysis.py,charts.py,polars_engine.py,polars_charts.py}`; analytics `{agglomerative_policy.py,agglomerative_preflight.py,adaptive.py,schema.py,service.py,estimators.py,preflight.py,scope.py,feature_policy.py,feature_candidates.py,catalog.py,parameters.py}`; visualization `{contracts.py,service.py}`.

Tests: analytics `{test_agglomerative_policy.py,test_expansion_c08_contract.py}`; dashboard `{test_expansion_gantt_replay.py,test_chart_catalog.py}`; support `{analysis.py,charts.py}`. Scientific modules and their tests are owned by inference/visual; Agent/shared source/tests by mining.
