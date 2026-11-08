# C08 Gantt backend validation

Owned changes: `backend/app/features/visualization/gantt.py` and `backend/tests/dashboard/test_expansion_gantt.py`. Central wiring and the common Polars temporal-membership repair belong to compute/root. No frontend, public/shared writer, dependencies, locales, staging or commits were changed by this role.

Tests preceded implementation and initially failed with the expected missing module. Direct fixtures were corrected to quote the reserved `start` alias. The module compiled and passed11 direct scientific tests before `MODULE_READY`, then central enums/dispatch were connected.

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_gantt.py -q -o faulthandler_timeout=20
12 passed, 1 warning in 6.72s
```

TestClient explicitly used `additional_permissions.network.enabled=true`. The warning is the existing Starlette/httpx deprecation.

Verified native ns endpoint membership, all exact duplicate tuple matches, separate duplicate-label lanes, real milestones versus positive intervals collapsed by float geometry, exact integer-nanosecond duration text, same-column milestones, NULL/literal/blank task/resource identities, missing/nonfinite/reversed endpoint errors, mixed ns/us reversal that implicit SQL casts can conceal, full2,000 cap and explicit2,001 recovery, DATE UTC behavior, mixed DATE/timestamp policy in both directions, timezone/DST elapsed duration, actual HTTP, SQL/Polars parity and all four native IN permission roles without overlap brush.

A coordinator review clarified the mixed DATE policy. Tests first reproduced a requested New York zone shifting a DATE calendar boundary; the effective zone now becomes UTC if either endpoint is DATE, while requested zone and policy remain visible. All-timestamp intervals still use the requested zone. Native comparisons and durations reconstruct exact Python integer nanoseconds from server epoch_ns or epoch_us ticks, before float geometry, avoiding ns/us cast truncation and integer subtraction overflow.

The added Gantt→legacy Polars bar replay initially failed SQL2 versus Polars0 because temporal strings had different engine formatting. Compute/root repaired the shared typed literal/delegation path without changing Gantt predicates or global operators. The final12-test run includes that replay and succeeds. Common table/native replay and broader shared fixtures are separate owner evidence, not counted in this total.

An informational final-module probe used one in-memory DuckDB connection and2,000 virtual chronological two-minute task intervals,50 repeated task labels and20 resources. `gantt.run` elapsed **0.100934 seconds**, retained2,000 source/display records and lanes, serialized **1,686,062 JSON bytes**, process peak RSS **227,428KiB** including Python/scientific imports. Timer excludes source construction and JSON encoding. This is not a browser/viewport measurement or production SLA; final renderer gates remain with UX/coordinator.

Only a bounded full interval set enters Python; no random/latest subset, interval aggregation, missing-endpoint current-time fill or silent repair occurs. Lane ordinal is a display position, not a source row ID. Source/result/tests are frozen for integration.
