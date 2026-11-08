# C07 classical seasonal decomposition scientific verification

Assigned files:
- backend/app/features/analytics/seasonal_decomposition.py
- backend/tests/analytics/test_expansion_seasonal_decomposition.py

Four standalone ordered APIs use compute's regular_series adapter. The module is classical centered moving-average/phase decomposition; it is not STL, forecasting or a significance test. No new runtime dependency was added.

## Actual tests

TDD first failed because the module did not exist. Initial known-component/grid/window/units suite: **15 passed in2.65s**. Module import/compile and diff checks passed before MODULE_READY was sent and the central schema/hooks were published.

Two public configured-engine service checks initially exposed a test assumption: source dtype correctly remains DOUBLE for SQL and float64 for a dataframe. The test now compares the common cohort fields while explicitly checking both truthful source dtypes; numerical/cohort behavior was unchanged.

Dedicated suite including those routes: **17 passed in4.57s**.

Final network-enabled API/Agent/public/central run:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_seasonal_decomposition.py backend/tests/analytics/test_expansion_c07_contract.py backend/tests/ai/test_expansion_seasonal_tools.py backend/tests/dashboard/test_expansion_seasonal_public.py -q`

**25 passed in8.52s**, with one existing Starlette/httpx deprecation warning. Commands overlap and counts are not added together.

## Verified behavior

- Independent period4 fixture observed=[7,9,11,13,7,9,11,13], centered filter=[.125,.25,.25,.25,.125]: interior trend10, seasonal[-3,-1,1,3], residual0, two edge nulls per side.
- Odd-period linear trend plus a known zero-mean seasonal pattern recovers expected components, beyond merely checking reconstruction.
- Multiplicative constant-trend data recover the known mean-one seasonal factors and residual1.
- Additive zero/positive constants and multiplicative positive constants remain valid.
- Minimum two cycles, fewer-than-three warning, strict positive multiplicative measurements and no hidden period reduction.
- Trend/residual edge nulls stay unavailable; bounded table/plot display retains edge transition indices and reports omitted display rows.
- Monthly calendar and daily DST cadence are distinct from equal elapsed spacing; latest windows retain source/selected/older counts and phase origin.
- Missing selected measurements, duplicate/gapped order and insufficient cycles reject without interpolation or deleting rows.
- Preflight uses loader/constraints only and does not call decomposition.
- All selected observations fit the components. Changing displayed component does not change their values/cohort.
- Additive components use measurement units. Multiplicative seasonal/residual ratios are dimensionless; each plot contains only its selected coherent unit group.
- Finite engineering plot coordinates, explicit display scale, raw values/text/status and no fake-zero edge values handle ±1.7e308.
- Plot extended multi-line dispatch is explicit and preserves disconnected null edges.
- Public SQL and dataframe routes on both configured engines agree numerically and chronologically; auto120 observations/window100 retains the latest100 with20 older rows excluded.
- Actual Agent/public/snapshot tests preserve bounded diagnostic/phase aggregates and selected artifact semantics without generic raw component-row admission.

## Cost observation

A standalone installed-SciPy probe of FFT centered MA plus phase aggregation at N100000/period10000 took .018824s with process peak102520KiB and high-water increment4628KiB. It produced90000 trend-supported rows and10000 edge-null rows. This excludes the source loader, JSON serialization and UI and is not a wall-time SLA.

No locale/commit/staging changes. Assigned source/test files pass git diff --check.
