# C07 ACF chart backend validation

Owned changes: `backend/app/features/visualization/acf.py` and `backend/tests/dashboard/test_expansion_acf.py`. The shared regular-series adapter and central schema/catalog/dispatch belong to compute. No frontend, public/shared writer, dependency, locale, staging or commit changes.

Tests were written before implementation and initially failed with the expected missing module. The module imported/compiled and 13 direct kernel plus real shared-loader cohort tests passed before `MODULE_READY`. Public wiring waited for that bridge and the coordinator's previous-cycle gate. Final network-enabled tests then passed:

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_acf.py -q -o faulthandler_timeout=20
14 passed, 1 warning in 5.74s
```

TestClient explicitly used `additional_permissions.network.enabled=true`. The warning is the existing Starlette/httpx deprecation.

Independent 1,400-digit Decimal references validate all lags on small ordinary, shared-offset, opposite ±1.7e308 and subnormal series. Direct dot products cover every lag on a seeded127-point series, while a known [1,0,0,0] fixture gives [1,−1/12,−1/6,−1/4], detecting circular-correlation mistakes. Tests cover translation/scale invariance, zero-padding, lag0=1, requested/effective lag clamping and constant-series unavailability without a fabricated curve.

Actual shared SQL-loader tests cover native HUGEINT order steps beyond Float64 integer precision, nanosecond timestamps, calendar months versus irregular elapsed spacing, full versus latest window bounds/counts, selected-window missing-value rejection, older missing-value recovery, duplicate/gap rejection and100,000 selected rows with1,001 bounded lag values. Actual HTTP, SQL/Polars entrypoint parity and New York daily calendar cadence across DST pass. Read-only shared selector grants are empty, including lag0; no source point/brush predicates are generated.

Compute review corrected the inherited generic chart note: it now starts with **Selected contiguous ordered cohort; exact full-source order validation may scan/spill**, avoiding an apparent full-population-statistics claim for a latest window. The source/window/cadence receipt remains authoritative. Constant projected measurements return a clear422 unavailable diagnostic; valid constant seasonal decomposition is intentionally a separate case.

The numerical kernel anchor-centers before scaling where subtraction is finite, uses a safe scaled fallback across opposite extremes, then centers the dimensionless series. FFT padding is at least2N−1 and covariance uses the biased common-denominator normalization. The ±1.96/√N band is an approximate individual-lag white-noise reference, not a simultaneous confidence interval, proof of independence or automatic order selection. No original measurement rows enter the chart result.

Informational final-pipeline probe: in-memory DuckDB, virtual source `SELECT i::BIGINT t,sin(i::DOUBLE/7) v FROM range(1000000) q(i)`, auto scope/window100,000/max lag1,000. `acf.run` elapsed **0.800477 seconds**, source1,000,000/selected100,000/older900,000 rows,1,001 output lag rows, **71,692 JSON bytes**, process peak RSS **273,144KiB**. The timer includes native full-source order validation, latest collection, regular-grid validation, FFT and result construction; excludes source construction/JSON encoding. Peak RSS includes imports and full-source engine validation, not merely the bounded FFT array.

The earlier D04 kernel-only100k probe was .03517 seconds, peak68,204KiB and direct-dot probe error≤5.64e−18. It excludes SQL/loader/JSON and is not a comparison workload or service SLA. Neither observation validates100M rows. Source/result/tests are frozen for integration.
