# C02 visual backend validation

Implemented only `backend/app/features/visualization/dumbbell.py` and `backend/tests/dashboard/test_expansion_dumbbell.py`. No staging or commits.

Scientific tests were written before implementation. Initial run failed at collection with the expected `ModuleNotFoundError: app.features.visualization.dumbbell`. After implementation, five direct scientific tests passed; the final network-enabled run included the real HTTP route and both chart entrypoints.

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_dumbbell.py -q -o faulthandler_timeout=20
6 passed, 1 warning in 6.68s
```

Execution explicitly granted `additional_permissions.network.enabled=true` for TestClient. The warning is the existing Starlette/httpx deprecation.

Covered independent 700-digit Decimal references for endpoint means, separately scaled huge/tiny endpoints, cancellation, zero, finite endpoints with overflowing difference, strict JSON serialization, asymmetric missingness and complete-pair denominators, NULL/literal category collisions, category selection replay matching complete plus excluded rows, the 200/201 category boundary including excluded-only categories, one million source rows without sampling, Decimal projection metadata, SQL/Polars entrypoint equality, and actual chart HTTP/filter responses.

Production computation remains a native DuckDB grouped plan. Only at most 201 category aggregates leave the database. Each endpoint is normalized by its own category maximum absolute value before its mean is computed, avoiding the experimentally reproduced `AVG(1.7e308)` overflow on two identical finite rows. Delta overflow preserves finite endpoint means and returns `delta=null, delta_status=overflow`. Category predicates are constructed before display conversion.

Result contract and source are frozen. Means use float64 projections and remain subject to ordinary floating-point rounding; Decimal/large-integer precision warnings are preserved in metadata and notes.

Coordinator-authorized metadata follow-up: display normalization now considers plotted and excluded-only categories together. An excluded-only NULL is displayed distinctly from the literal string `(결측)`; raw category and predicate identities remain unchanged. Added this case to the existing complete-pair test and reran the same network-enabled suite: **6 passed, 1 existing warning in 5.27s**. Source frozen again.
