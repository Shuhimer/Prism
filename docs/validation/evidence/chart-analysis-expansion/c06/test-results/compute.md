# C06 central backend — focused freeze

Only pure helpers/tests were staged while C05 UI work continued. Public Literal/catalog/hooks were published only after both scientific owners sent MODULE_READY with import/compile and science tests passing. No Agent/shared-route source was edited in this backend-only phase.

## Full numeric summary path

welch_anova is outside the categorical registry. New numeric_summary_handlers runs after INDEPENDENT column batching in SQL/frame/preflight. SQL filters apply before the full summary call; only bounded native group summaries leave DuckDB. Auto/exact are full data; sample/latest/model storage/scenario/tuning reject, including before the saved-scenario shortcut. The actual SQL scanner is explicitly reported as DuckDB for both configured entry modes.

Source groups with n0, short or zero variance retain their descriptions. Preflight permits structurally valid descriptive-only runs and never calls the F survival solver. Combined tables preserve F/df/raw+Holm p, availability/status and group Ns. Even an all-unavailable family retains requested family_size, no_available_p_values and null Holm fields; it no longer uses generic distribution-plot wording. Other methods retain their prior family behavior.

## Bump

rank_order high/low, competition ties and20entities/500periods/10000cells are discoverable. No hidden latest/top-k. Numeric/time axes preserve period spacing, and permissions permit period range + entity membership only; rank is not a source predicate. Saved metric references reject initially because the native aggregation path does not implement formula semantics. Ordinary numeric columns/selected aggregation remain supported. Source axis helpers and shared valid fixtures were updated without changing old chart behavior.

## Validation

All HTTP tests used the required network grant.

- New central Welch tests: **5 passed**,6.55s.
- Broad Welch valid/invalid/API-board and bump chart/time cases: **11 passed**,7.07s.
- C01–C06 central/catalog/recommendation/adaptive regression: **170 passed**,25.00s.
- All40 chart API kinds/time contracts: **83 passed**,21.77s.
- compileall and git diff --check passed.

Meaningful tests cover one-million-row virtual SQL with raw-frame loading forbidden, exactly20 collected group summaries, source/eligible receipt, large1e16 offset F8/p.105572809 SQL/frame equality, n0/short/zero descriptive-only batches, no F solver in preflight/unavailable runs, all-unavailable Holm family3, mixed computed/unavailable correction family, and scenario rejection before historical snapshot access. Shared valid method/chart fixtures remain dynamic and no assertions were skipped or weakened.

## Actual reference/cost evidence

compute-welch-reference-probe.json demonstrates raw SciPy shifted observations giving F4/p.183503419 where exact Float64-observation reference and centered SQL summaries give F8/p.105572809. Huge/tiny, opposite-extreme and subnormal cases remain finite in the summary approach despite raw SciPy NaN. The1M engine/20-summary query measured .294s, with exact integer-residual reference agreement. Fixed-precision high-precision summary arithmetic is distinct from the input Float64 projection; this is not an SLA or100M-row service validation.

Owned new helpers: numeric_summary_handlers.py, welch_anova_policy.py, welch_batch_summary.py; new central test_expansion_c06_contract.py. Existing central dispatch/scope/catalog/batch/axis/contract files and shared fixtures were updated. Scientific modules remain inference/visual-owned. No commits/staging, locales or protected user-file changes.
