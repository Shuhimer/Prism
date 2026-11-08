# C07 — chronological scope, seasonal privacy and catalog discovery

Final network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_seasonal_tools.py backend/tests/dashboard/test_expansion_seasonal_public.py backend/tests/ai/test_expansion_acf_tools.py backend/tests/dashboard/test_expansion_acf_shared.py backend/tests/ai/test_expansion_catalog_wire_budget.py -q --tb=short
```

Result: **10 passed in 7.06s**, with one existing Starlette/httpx deprecation warning.

## Seasonal analysis and public scope

- The actual assistant catalog/validate/submit/provider loop completes a real monthly calendar decomposition. A 12-row source with an old missing observation uses an explicit eight-row contiguous latest cohort; legacy `sample_size=5` does not reinterpret the window. Actual source/selected/older Ns, month cadence, timezone and selected-window validation scope remain correct.
- Independent period4 phase values [-3,-1,1,3] are available through bounded aggregate reporting. The raw time/component table is never admitted to AI output. Injected raw observations, nested source IDs and unknown phase-table columns are stripped.
- A real period64 run returns 40 phase aggregates and explicitly reports 24 omitted phases. Preflight is run with both `run_sql` and the actual decomposition kernel forbidden, proving it validates constraints without solving.
- Actual additive and multiplicative snapshots preserve period/model, four edge nulls, component support, phase origin, reconstruction metadata and units. Multiplicative seasonal values remain dimensionless. Dashboard filter edits do not refit stored analysis.
- Public summary metadata contains no phase/model arrays or raw component observations. Public plot/table routes return only the explicitly selected stored artifact, with the minimal scope/unit/edge diagnostics alongside it. Summary fallback is prevented from accidentally returning the first raw component table.

## ACF

- Actual assistant apply/render/save uses the same native monthly cohort as decomposition, including equal source/window boundaries, cadence, timezone and exclusions. Requested lag40 clamps to seven for eight selected observations; lag0=1.
- Shared selection permissions are empty, including for lag zero. Attempts to filter original order, measurement or lag reject before submission.
- Constant ACF rejects without a fake curve, while positive constant additive/multiplicative decompositions remain valid.
- Duplicate native order outside the selected window and a missing measurement inside the selected window both reject through actual chart and analysis APIs. Missing observations are not silently deleted or compressed.

## Catalog wire budget

The actual provider loop calls `chart_catalog`, `analysis_catalog` and `supported_features`. All return useful contracts within the existing 64,000-character per-tool limit after C07 exposure. This is a retained regression gate for subsequent extensions; no generic limit was increased and no unnecessary capability compaction was applied while outputs still fit.

Production ownership: `seasonal_receipts.py`, narrow agent aggregate reporting and shared minimal receipt forwarding. Providers and sharing grant/PostgreSQL transport are mocked; ordered SQL loading, SciPy/FFT decomposition, actual local jobs, public routes and saved dashboards are real. No central dispatcher/frontend/locales/root-document edits, commits, staging or push.

## Incoming-filter review follow-up

`backend/tests/dashboard/test_expansion_acf_shared.py`: **5 passed in 6.06s** after adding an actual shared-handler execution case. ACF alone grants no selectable columns. A saved sibling line chart grants its visible date range; applying that authorized incoming range recomputes ACF on eight contiguous observations, while outgoing lag selectors remain empty. A broader authorized range spanning an actual missing date reaches the real regular-series validator and returns an irregular-grid error, rather than compressing time. Only grant/repository transport is replaced; the filtered chart/loading/FFT pipeline executes under the owner scope. No permission or production-code change was needed.
