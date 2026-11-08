# C04 — assistant, privacy and saved/public integration

Network-enabled final command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_mixture_tools.py backend/tests/dashboard/test_expansion_mixture_public.py backend/tests/ai/test_expansion_ohlc_tools.py backend/tests/dashboard/test_expansion_ohlc_shared.py -q --tb=short
```

Result: **11 passed in 7.64s**, with one existing Starlette/httpx deprecation warning.

Late scientific projection fix: GMM plots now use standardized fitted-feature coordinates to avoid extreme original-unit browser-axis overflow. The safe receipt explicitly preserves `plot_coordinate_space`; lean public plots retain `coordinate_space`, projection feature names and original axis labels. Post-change GMM assistant/public rerun: **7 passed in 6.65s**. Component means/covariance tables remain in original units.

Final explicit named-X/Y-label public assertions: **2 passed in 6.01s** (`backend/tests/dashboard/test_expansion_mixture_public.py`).

## Gaussian mixture

- Actual assistant catalog and `run_analysis` provider loop submits a numeric GMM job. The real local worker fits an automatic settings-bounded cohort from 300 complete observations plus one invalid row. Stale unselected target/group/order context does not enter complete-case filtering. Source, eligible, selected, fitted and displayed scopes remain distinct.
- A follow-up actual `get_analysis_result` tool exposes explicit component aggregates through `mixture_model`, including final likelihood-space metadata, covariance family, applied settings, convergence, weights/means/covariance, scaling/statuses and structural budget. The numeric model stays outside the categorical aggregate-handler registry.
- GMM is deliberately absent from the generic assistant table allowlist. An injected table with the friendly `Component weights` title cannot expose observation assignments. Unknown responsibility fields and nested private SQL fields are omitted.
- Public validation and an over-budget exact execution never call model fitting; a fit guard proves this. Persistence, tuning and a fully populated saved-scenario request reject through the real public API, protecting the global scenario-shortcut path.
- Real background analyses cover a one-feature/one-component spherical baseline and an adaptive ten-feature/eight-component full-covariance fit. Both are persisted, attached to dashboards, filtered and restored without refitting.
- Shared public results retain minimal diagnostics and the selection receipt. The later artifact-scope correction below removes full component/scaler state; only an explicitly selected table may carry its own component statistics. Injected assignments, nested scaler SQL, membership responsibility arrays and resource source IDs cannot pass the diagnostic schema. No private dataset ID or provenance appears in the public result.

## OHLC

- Actual typed assistant `apply_visualization` uses time/open/close/low/high roles. The resulting chart is rendered, saved and restored through public APIs with all five roles intact.
- Actual chart output distinguishes eight source rows, six valid candles, two excluded rows, three displayed candles and three older valid omissions. Selecting a displayed candle's time predicate requeries exactly one source row.
- Shared selection permissions expose only the time range, never price roles. Public sanitization preserves the complete display-window/exclusion receipt while dropping provenance.
- An older duplicate timestamp outside the display window still rejects, demonstrating validation occurs before truncation. A single flat candle may reuse one numeric column in all four price roles.

Production ownership was limited to `agent.py`, the authorized GMM receipt projection in `cluster/shared_boards.py`, and new `features/analytics/mixture_receipts.py`. The pure helper limits components/features/covariance dimensions and explicitly filters nested model/scaler/budget/status fields; it never forwards a model object, pickle or individual allocations. Shared grant/PostgreSQL transport and provider responses are mocked, while public routes, model fitting, SQL selection, local background jobs and dashboard persistence are real.

New tests: `backend/tests/ai/test_expansion_mixture_tools.py`, `backend/tests/dashboard/test_expansion_mixture_public.py`, `backend/tests/ai/test_expansion_ohlc_tools.py`, `backend/tests/dashboard/test_expansion_ohlc_shared.py`. No staging, commits, push or locale changes.

## Root-requested public artifact-scope correction

Shared GMM receipts previously included full component weights/means/covariances and scaler state beyond the selected plot. They now use a separate minimal public projection; authorized assistant summaries retain the bounded full component aggregates.

Public receipts omit all model arrays, full feature names, weights, scaler centers/scales, fitted parameter dictionaries and membership arrays. They expose convergence/iterations, fitted/displayed/cohort counts, feature count, bounded resource diagnostics, scalar original-unit range warning and constant-feature count. Named constant/projection features are restricted to the one or two features actually rendered by a plot; a summary/table receipt adds no extra feature names. An explicitly selected table still returns that table's own artifact, without adding portable model state alongside it.

Actual ten-feature/full-covariance regression verifies that a public two-feature plot contains neither hidden eight feature names nor hidden model statistics. The authorized assistant still receives its full aggregate receipt. Public selected-mean-table access remains intact, with all forbidden receipt fields absent. Job/grant authorization remains before projection; no root-owned cluster test file was edited.

Final network-enabled GMM assistant/public command: **7 passed in 6.52s** (`backend/tests/ai/test_expansion_mixture_tools.py`, `backend/tests/dashboard/test_expansion_mixture_public.py`). This security scope supersedes earlier full-receipt public expectations.
