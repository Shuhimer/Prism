# C07 central backend validation

Status: central integration frozen. Both standalone module READY signals (ACF13 science/shared-loader checks; seasonal15 science checks) and coordinator's actual C06 UI clearance preceded public enum/catalog publication. No new dependency, cache framework, commits, locale changes or protected user-file edits.

## Behavior

`regular_series.load_sql/load_frame` return one typed native-order contiguous window and a finite Float64 measurement vector, at most100,000 rows. Full-source unique/nonmissing/finite order validation remains exact. SQL executes full count/distinct in the engine and may scan/hash/spill; bounded Python output is **not** a constant-cost scan or a100-million-row validation claim. SQL native `fetchall` avoids Arrow UHUGEINT corruption; timestamp VARCHAR parsing preserves nanoseconds. Integer/Decimal order steps remain exact. Float32/Float64-only roundoff tolerance is bounded below1% of the step and disclosed in cadence; actual missing-step gaps reject.

Calendar/month/DST validation differs from elapsed-grid validation; naive timestamps retain existing UTC semantics. Only selected-window measurements/cadence are validated; omitted older measurement validity is unknown. Receipts disclose source/selected/older counts, bounds, requested/applied scope/grid, timezone, precision and exact validation cost. No deletion, interpolation or random sampling occurs. Analysis auto/exact/latest maps to auto/full/latest; scenarios/persistence/tuning reject before saved-scenario shortcuts. The ordered lazy dispatcher is separate from aggregate categorical and numeric-summary families. Preflight loads/validates the bounded cohort but never decomposes or computes FFT.

## Verification

- Shared loader + central ordered integration + complete adaptive suite: **93 passed in17.45s**. Includes actual1M-row SQL source→100k native window with900k omitted, generic frame materialization prohibited, bounded display coordinates, truthful unknown eligibility outside the window, and preflight decomposition monkeypatched to fail if called.
- Shared all-method valid/invalid fixtures, actualAPI→board projection, ACF and typed-time API subset: **11 passed in8.11s**, both execution-engine fixture settings.
- Previous C01–7 central/catalog/candidate/adaptive/all-chart regression:254 checks passed; one newly discovered fixture assumed every method used generic random adaptation. The fixture now exercises and asserts the actual ordered reader's100k/latest/native-boundary contract; all48 method-plan cases and all81 adaptive checks passed afterward. Existing assertions were retained for original methods, no skip added.
- Shared loader direct8 tests passed cleanly:1M→10-row collection; native UHUGEINT/Decimal; Float32 SQL/frame equality; Float64 jitter vs real gap; ns timestamps; calendar month/DST; full/latest scopes; missing/duplicate order and selected measurements; forbidden workflows.
- Scientific/public module tests are recorded by their owners; ACF final14 network-enabled checks passed. Their timing probes are observations, not SLAs.
- Python compile checks and `git diff --check` passed.

All TestClient checks used the authorized network-enabled execution sandbox; no sandbox-only hang was treated as a product failure.

## Frozen ownership

Central source: `backend/app/{analysis.py,sql_analysis.py,charts.py}`; analytics `{regular_series.py,regular_series_policy.py,ordered_handlers.py,schema.py,preflight.py,scope.py,feature_policy.py,feature_candidates.py,catalog.py,parameters.py}`; visualization `{contracts.py,service.py}`.

Tests/fixtures: analytics `{test_regular_series.py,test_expansion_c07_contract.py,test_adaptive_scope.py}`, support `{analysis.py,charts.py}`, dashboard `test_chart_catalog.py`. Broad fixture updates give seasonal an explicit complete measurement/order with unused roles cleared, and ACF's output axis is explicitly tested as lag/value rather than source time.

## DATE calendar follow-up

UX reproduced native DATE month cadence failing with requested America/New_York because interpreting date midnight as an instant crossed DST. The shared SQL DATE/native Python-date frame paths now retain the existing DATE effective-UTC calendar contract; receipts report actual UTC. Timestamp instants still use requested zone for calendar cadence. Added independent SQL/frame month-start and daily-across-DST DATE regressions. Shared loader plus central ordered checks: **14 passed in6.28s**. No schema change.
