# C03 central backend integration

## Chart-only track (frozen)

Implemented after coordinator's explicit chart-only trigger while Fisher cost policy remained under discussion. Added mosaic ChartKind, common service dispatch, no-numeric-Y exception, distinct scalar categorical x/group validation, category-only configuration, metadata and both native membership selector roles. Existing complete-pair module is owned by visual. One-level descriptive charts are valid; the independent Fisher 2×2 rule is not reused.

Validation (network grant for TestClient):

```
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_c03_contract.py backend/tests/dashboard/test_chart_catalog.py backend/tests/dashboard/test_expansion_mosaic.py -q
```

**87 passed**, 21.67 seconds. Covers no-Y/type contracts, one-level axis, two entrypoints, all 37 chart kinds through actual API, mosaic area/count/predicate/cap scientific checks. Earlier isolated role test passed. compileall and git diff --check passed.

Owned chart files: backend/app/charts.py; features/visualization/contracts.py, service.py; tests/support/charts.py; new tests/dashboard/test_expansion_c03_contract.py. Allowing explicit category x_type for mosaic/dumbbell matches their category-only contract; continuous/time axes remain rejected.

## Fisher cost investigation (not yet implementation)

See compute-p-cost-probe.json for four one-million-total-count, p-only measured cases. These input four counts, not one million raw rows. Conditional OR/exact-CI cost is a distinct component; coordinator observed large CI timeout. No source gate/registry/Fisher schema change was made before the five actual policy addenda and explicit analysis trigger.

## Fisher central track (frozen after five actual cost-addendum votes)

Implemented only after all five actual addenda accepted canonical cost-policy.md and the coordinator explicitly triggered analysis implementation.

- Added confidence_level default .95 finite [.5,.999], method fisher_exact, dedicated discoverable confidence control and conditional inference/component-budget metadata.
- New analytics/aggregate_handlers.py has a static immutable allowlist and lazy get_handler(method). Analysis frame, SQL and preflight share it; unknown/numeric baseline methods return None and retain existing dispatch. Mining owns the Agent call replacement.
- Fisher alone permits explicit sample<=8000; auto strategy remains full, component metadata advertises support-width4001 and total worker deadline5 seconds. Chi-square/McNemar retain full-only policy. Generic raw-frame adaptive materialization is bypassed by the Fisher module's aggregate hook.
- Fisher preflight retains ordered row/column levels and selection data without a solver. The scientific module owns uniform aggregate-count cohort sampling, JSONL child, timeout/reaping and status semantics.
- Recommendation screens scalar binary candidates without numeric spread; original baseline42 gates and C01/C02 policies remain separate.

Validation with network grant:

- Existing regression suite (C01/C02 central contracts, catalog, recommendation, adaptive scope): **137 passed**, 18.11s.
- New Fisher central contracts plus C01/C02 contracts: **12 passed**, 9.06s.
- Final new Fisher central contract file, including outer sampled snapshot receipt and full-population budget status: **5 passed**, 10.17s.

The final five cover static-only registry imports and catalog/scope consistency; confidence validation and Fisher-only sample allowance; preflight forbidden from launching a child; 120,004-row source with generic raw sampler forbidden, full p=1 retained and effects unavailable_budget; actual 10,000-row source→1,000-pair explicit sample with population/eligible/selected/seed/applied-confidence/snapshot/execution_scope.sampled_rows preserved. Full source tests are not 100M-row certification. A sample_rows omission found during integration was reported to inference and fixed in its module before the final gate passed.

Central source ownership adds app/analysis.py, sql_analysis.py; analytics/{aggregate_handlers,adaptive,catalog,feature_candidates,feature_policy,parameters,preflight,scope}.py; new tests/analytics/test_expansion_c03_analysis_contract.py. The earlier chart track remains frozen. No commits/staging or protected prior user files changed. compileall and diff check passed.

## Broad dynamic fixture repair

Root's broader run identified old numeric x/z fixtures being reused for the three new categorical methods. Added shared tests/support/analysis.py method-specific valid overrides, used by test_all_methods_contract.config and extended API/board projection test: chi_square/Fisher use binary a/b; McNemar uses the actual server category_token(1). The future Gaussian mixture fixture override is prepared without modifying production schema. Existing valid/invalid/API/board/scenario assertions are unchanged. Background polling now allows 10 seconds, exceeding the legitimate Fisher worker's five-second deadline, rather than imposing the old two-second harness window.

Network-enabled command:

```
.venv/bin/python -m pytest backend/tests/analytics/test_all_methods_contract.py backend/tests/analytics/test_extended_methods.py -q -k 'chi_square or mcnemar or fisher_exact'
```

**27 passed**, 416 deselected, 15.85s. Covers both engines, complete/missing fixtures, invalid features, real API/background job/snapshot/board projection for all three additions. No skips or weakened result assertions were introduced. Owned test fixture files: tests/support/analysis.py, tests/analytics/test_all_methods_contract.py, tests/analytics/test_extended_methods.py.
