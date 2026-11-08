# C06 bump backend validation

Owned implementation: `backend/app/features/visualization/bump.py` and `backend/tests/dashboard/test_expansion_bump.py`. No frontend/public/shared writer, dependency, locale, staging or commit changes.

Tests were written before implementation and initially failed with the expected missing module. The module imported, compiled and passed 14 direct scientific tests before `MODULE_READY` was sent to the central owner. Central enums/catalog/dispatch were published only after this bridge. Additional numerical cases and actual HTTP/permission tests then passed:

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_bump.py -q -o faulthandler_timeout=20
19 passed, 1 warning in 7.36s
```

TestClient used explicit `additional_permissions.network.enabled=true`. The warning is the existing Starlette/httpx deprecation.

Verified competition ties 1,1,3, high/low ranking, full per-period participants, null gaps, valid/source/excluded metric counts, NULL/literal/blank entity labels and all raw period/entity predicate replay counts. All six aggregations are exercised. Native HUGEINT/adjacent DECIMAL values and fractional mean/median comparisons retain distinct ranks even when displayed Float64 values tie. BIGNUM sums exceed HUGEINT without overflow; floating sums beyond Float64 preserve a finite original-unit Decimal text and overflow status instead of inventing a tie. Signed numeric zero is one native period, while genuinely distinct native periods that collide in Float64 coordinates are rejected. Extreme numeric period axes retain explicit scale and original selection coordinates.

Cap tests exercise 20 entities ×500 periods =10,000 cells, 21 entities and501 periods. They enforce explicit filter/coarser-grain recovery, with no hidden top-k/latest-period subset. A one-million-row test retains all eligible counts in at most10,000 aggregates. Actual typed-time/DST hourly buckets, real HTTP/filter responses and identical SQL/Polars entrypoints pass. A read-only shared-selector grant check permits only period range and entity membership, excluding measured Y. Public/shared writes remain with the integration owner.

Native SQL collects bounded period/entity summaries. Integer sums use direct BIGNUM conversion; Decimal sums use lossless fixed-scale coefficients. Bounded 120-digit summary arithmetic determines ranks before display conversion. Median retrieves only the native middle one/two values per eligible cell after an engine window operation; the engine may sort/spill, but Python never collects the N-row source. Floating aggregates use compensated scaled sums plus tiny finite residues and retain ordinary floating-point qualifications. Saved metric formulas are explicitly unsupported rather than silently bypassed.

Informational final-module probe: one in-memory DuckDB connection, virtual data `SELECT i%500 t,((i//500)%20)::VARCHAR g,(i%10007)::INTEGER v FROM range(1000000) q(i)`, sum/high. `bump.run` elapsed **0.964872 seconds**, returned10,000 cells and1,000,000 eligible rows, serialized **5,594,371 JSON bytes**, process peak RSS **113,676KiB**. This includes period/entity validation, native aggregation, Decimal ranking and Python receipts but excludes JSON time and source construction. It is one observation, not an SLA or comparison against the earlier SQL-only D04 shape probes.

Source/result/tests are frozen for central/UI integration. Float display projections remain separate from native aggregate text/rank, and rank-axis brushing is disabled.
