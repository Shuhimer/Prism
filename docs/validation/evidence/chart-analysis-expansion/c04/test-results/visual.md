# C04 OHLC backend validation

Owned implementation: `backend/app/features/visualization/ohlc.py` and `backend/tests/dashboard/test_expansion_ohlc.py`. Central contracts/dispatch and frontend remained with their owners. No staging, commits or locale edits.

Tests were written before implementation; initial collection failed with the expected missing OHLC module. Six direct scientific cases passed after implementation. The first full run exposed the not-yet-integrated central `ChartKind` literal; after the central owner added the hook, the unchanged route test passed.

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_ohlc.py -q -o faulthandler_timeout=20
7 passed, 1 warning in 6.46s
```

TestClient explicitly ran with `additional_permissions.network.enabled=true`. The warning is the existing Starlette/httpx deprecation.

Verified:

- Entire filtered source time uniqueness before price exclusion/windowing, including an old duplicate outside a one-candle window and distinct nanosecond instants that collide in projected epoch-millisecond coordinates.
- Separate missing/unrepresentable time, missing/nonfinite price and invalid-envelope counts; complete valid candles, older omitted valid candles and displayed rows reconcile with source rows.
- Latest ascending valid windows at 1, 5,000 and 20,000 candles, including 5,001/20,001 source rows and metadata start/end boundaries; changing the display window preserves full validation counts.
- Up/down/flat directions, flat candles with one numeric column reused for every price role, DATE coordinates and Decimal projection warnings.
- Native Decimal envelope validation before float64 projection, including an invalid low bound separated from open by only 1e-18; rendering precision loss cannot conceal the invalid supplied envelope.
- DST fallback instants, microseconds, requested timezone receipt, time-only selection replay, real HTTP chart/filter responses and identical SQL/Polars entrypoint output.
- Strict finite JSON serialization and the ECharts-compatible open/close/low/high value order.

Production computation stays in native DuckDB plans. Only a duplicate witness, one summary aggregate and at most `max_points` supplied candle rows leave the engine. The display is the latest valid chronological window, with all older source data still validated. It is not random sampling or implicit time bucketing. Prices and time selection coordinates use float64 projections with explicit coordinate metadata; prices at risk of original Decimal/large-integer precision loss receive warnings. Source/result contract and tests are frozen for integration.

Coordinator-authorized native-direction correction: a new test first reproduced HUGEINT open=2^53/close=2^53+1 being incorrectly marked flat after rendering projection. Direction now uses a native SQL comparison before projection; metadata records `direction_basis=native_prices`. Projected prices can still tie and retain the explicit precision warning. Added HUGEINT-up and adjacent-Decimal-down tests plus SQL/Polars and actual HTTP native-direction checks. Final network-enabled suite: **8 passed, 1 existing warning in 6.68s**. Source/result frozen again.
