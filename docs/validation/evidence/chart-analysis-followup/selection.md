# R03 implementation selection — no additions quota

All five actual R01 reviews and all five actual R02 peer responses are present. The following capabilities are selected together because they address independently verified gaps, not because a round needs a fixed number of new names.

## Selected

1. **Joint missingness chart**, two views: exact NULL-pattern intersections for2–8 chosen columns (at most256 masks), and full-source co-missing/pairwise availability evidence for2–20 chosen columns. Leading pattern display is bounded with exact omitted-pattern and omitted-row counts; no synthetic Other intersection. Marginals, all-observed counts, typed NULL/NaN/blank policy and accessible aggregate tables remain explicit. Current filter language cannot express exact observed+missing patterns: these views receive source filters but create none.
2. **PACF chart**, distinct from ACF. Reuse the exact regular-series/window adapter. Fixed biased-autocovariance Yule–Walker/Durbin–Levinson, FFT covariance plus bounded recursion, default40 lags and maxmin(1000,N−2),100k maximum contiguous selected observations. Approximate pointwise white-noise reference bands, no p-value/automatic AR-order choice/native lag filters. Constant/singular/numerically unavailable components stay explicit.
3. **Existing mean-test contract fixes**, all together: requested confidence_level for one-sample and Welch, paired-complete mean-difference interval for paired t, stable raw-unit effect/SE/df/bounds/status. Do not attach t intervals to Wilcoxon or call pointwise intervals simultaneous.
4. **Existing Hotelling contract completion**: optional exact feature-name mapping `null_mean_by_feature`; scalar `null_mean` remains fallback only when no map is supplied. Reject partial/extra/nonfinite mappings; preserve rank/full-covariance and unit-aware computation without pseudoinverse under the ordinary F reference. Table-first reference/difference/rank/conditioning evidence.
5. **Existing binary classifier diagnostics**: reliability and Brier, precision–recall and step-weighted AP, ROC and AUC. Use the same untouched evaluation predictions, fixed ten reliability bins, correct ties/endpoints/prevalence/class orientation and explicit unsupported-multiclass status. No calibration fitting, threshold optimization or new classifier ID.
6. **Existing regression diagnostic views**: residual versus fitted, residual distribution and residual Q–Q, same already-recorded evaluation predictions. Full evaluation statistics precede bounded display. Cover legacy, advanced and streamed OLS adapters without collecting unbounded source rows; identify any genuinely unavailable component explicitly, never label an incidental scatter sample as the full holdout. Residual=actual−prediction; stable coordinates and raw/status evidence, no derived source filtering or automatic assumption-test claims.
7. **Existing evidence usable by the assistant**: reuse safe structured evaluation projection and method-specific bounded confusion/PCA-loading/coefficient/importance aggregates, plus discoverable and selectable diagnostic artifacts. Keep assignments, raw model/probability/prediction arrays, source row keys and unknown nested fields excluded. Preserve ordinary64k tool response limits.
8. **End-to-end artifact contract and catalog roles** for every selected capability: UI settings/preflight, legacy default, same-run switching without refit, saved dashboard/restore/public selected-artifact isolation, actual Agent use, compact/readable plots and data alternatives. This is required integration, not an additional algorithm count.

## Canonical integration contract

- Keep legacy `result.plot`, metrics and tables unchanged as the default. Add `result.diagnostics` keyed only by `reliability`, `precision_recall`, `roc`, `residual_vs_fitted`, `residual_distribution`, `residual_qq`.
- Each component records status/reason, bounded plot/tables/metrics and a small scalar receipt/evaluation projection. Missing historical diagnostics are unavailable and never reconstructed by refitting.
- Saved widget field **diagnosticKey** selects a component; absent means legacy default. Server typed tool/query input **diagnostic_key** follows Python naming. Do not introduce another plot_variant alias. Validate selected key against the authorized completed run and selected child, component status and requested view/table. Public output contains only the selected artifact and minimal associated evidence, never sibling diagnostics.
- Hotelling request field is **null_mean_by_feature**. Missingness chart request field is **missingness_view** (`patterns` or `co_missing`), using dimensions rather than fake X/Y. New chart kinds are **missingness** and **pacf**. Analysis method count need not rise for corrections/diagnostics of existing methods.

## Ownership

- Visual: missingness science/server module and chart tests; pure stable regression diagnostics kernel/tests.
- Inference: pure mean-inference, Hotelling and PACF kernels/science tests. No shared legacy entrypoint edits.
- Compute: central schemas/catalogs/dispatch/preflight/roles and calls from analysis.py, advanced_analysis.py, analysis_compare.py, sql_analysis.py; streamed-OLS full-evaluation diagnostic adapter and central integration tests.
- Mining: pure classifier diagnostics plus supervised.py integration, safe Agent/get-result selector, shared/saved widget diagnostic validation/projections and provider/privacy tests. Coordinate with compute before changing any overlapping board schema file.
- UX: frontend types, missingness/PACF mapping/options/data alternative, confidence/null-map controls, consistent diagnostic picker and saved selection; frontend tests. Root owns locale catalogs.
- Root: canonical decisions/protocol ledger, translations/docs, independent end-to-end gates and Git. A supporting browser coordinator may implement harness/captures; it is not a sixth canonical discussion perspective.

## Explicit conditional outcomes

Planned contrast families, fair ranking between arbitrary saved runs, and general dependent-design supervised validation are not implemented by these corrections. Contrasts require an explicit requested-pair×feature family, typed identities and unavailable-group accounting; one existing Welch pair remains available. Fair ranking requires actual common evaluation membership, not seed/N alone. Dependent-design support requires both outer and inner CV policies and excluded design predictors; an outer-only switch would retain leakage. These contracts are not silently approximated, and no new algorithm is added merely to meet a quota. R04/R05 must reassess genuine new evidence and fix selected-scope issues; they may pass without new additions.
