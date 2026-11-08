# C02 central backend integration

Frozen after actual D01–D05 exchange and explicit implementation assignment.

- ChartKind dumbbell; category-X, distinct numeric y/secondary_y, mean-only and no extra series; common service dispatch and X-only selection roles. Catalog declares endpoints, complete-pair mean, category cap 200.
- AnalysisConfig method=mcnemar, positive_category string default empty with 8,192-character schema budget; module enforces its stricter UTF-8 byte budget.
- SQL/frame/preflight full aggregate early hooks dispatch chi_square and mcnemar independently; default numeric features are never injected. Preflight preserves category_levels even when positive is unset. Full-only scope rejects sample/latest/tuning/persist through module validation/guard.
- Binary-paired feature policy and ordered before/after/positive-state metadata; low-cardinality recommendation accepts a constant single column and never infers positive state. Existing categorical and original numeric policies remain separate.
- Baseline numeric policy tests now explicitly name the original 42 methods, allowing future additions without incorrectly applying old gates to them.

Validation command (network grant enabled for TestClient):

```
.venv/bin/python -m pytest backend/tests/analytics/test_expansion_c02_contract.py backend/tests/analytics/test_expansion_catalog_contract.py backend/tests/analytics/test_catalog.py backend/tests/analytics/test_feature_candidates.py backend/tests/dashboard/test_chart_catalog.py -q
```

Result: **136 passed**, 20.01 seconds. Only existing Starlette/httpx deprecation warning. This includes HTTP preflight discovery, direct SQL/frame result parity, 120,004-row McNemar aggregate execution with generic sampler/raw-frame path forbidden, all 36 chart API kinds, C01 chi-square/ECDF metadata and baseline numeric gates. Two earlier isolated policy/recommendation tests also passed. compileall and git diff --check passed.

Owned modified files: app/analysis.py, charts.py, sql_analysis.py; features/analytics/{adaptive,catalog,feature_candidates,feature_policy,parameters,preflight,scope}.py; features/visualization/{contracts,service}.py; tests/support/charts.py, tests/analytics/test_expansion_catalog_contract.py; new tests/analytics/test_expansion_c02_contract.py. Scientific feature modules remain owned by visual/inference agents. No commit/stage, protected benchmark or prior untracked files changed.

The 120,004-row integration fixture is not a 100-million-row validation. C02 has no new SLA claim or full-scale benchmark in this evidence.
