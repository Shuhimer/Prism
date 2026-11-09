# R03 implementation / R04 QA — mining and safe workflow integration

Final network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/analytics/test_followup_classifier_diagnostics.py backend/tests/ai/test_followup_diagnostic_tools.py backend/tests/dashboard/test_followup_diagnostic_artifacts.py backend/tests/dashboard/test_followup_inference_and_residual_artifacts.py backend/tests/ai/test_followup_joint_chart_tools.py backend/tests/ai/test_expansion_catalog_wire_budget.py backend/tests/ai/test_agent.py backend/tests/contracts/test_architecture.py -q --tb=short
```

Result: **86 passed in14.92s**, with the existing Starlette/httpx deprecation warning. This comprises28 owned follow-up cases, one actual three-catalog wire case,54 adjacent assistant cases and three architecture cases. Shared job polling comes from `tests/support/analysis_jobs.py`, not another executable test module.

## Classifier diagnostics and scientific references

`classifier_diagnostics.build` adds three stored components to the existing classifier results; no new model or analysis ID is introduced. Fixed ten-bin reliability/Brier, nontrapezoidal average precision/PR and ROC/AUC consume the exact previously computed holdout arrays/class order. Spies prove exactly one original fit and split for each of logistic, random forest and gradient boosting classification; the diagnostic kernel leaves its inputs unchanged. Metrics use the complete evaluation before deterministic curve display thinning. No calibrator, test-set threshold search, serialized probability vector or threshold-score array is added.

Hand fixture scores0,.5,.5,1 give Brier.125, AP5/6 and AUC.875. Tests verify tied-score updates, closed endpoint1, empty-bin gaps, positive-class reversal, pre-thinning metrics and sparse/unavailable statuses. Multiclass and absent/invalid evaluation classes retain explicit unavailable diagnostics while default confusion results remain valid.

## Strict stored-artifact contract

`diagnostic_contract.py` defines only the six selected keys. Method-specific discovery and selection reject cross-family components, even when a stale/forged saved component exists. Selection occurs after existing authorized run/child lookup, validates availability/view/table index and never falls back or refits. Widgets use diagnosticKey; typed tools use diagnostic_key. Unsupported widget aliases reject explicitly. Legacy absent-key widgets remain supported.

Actual saved/public tests switch all six views on completed classifier/SQL OLS/ridge jobs. Root markers diagnostic_key and diagnostic_receipt prevent double selection. Public output contains one chosen plot/table/summary and its safe evaluation/receipt, not sibling diagnostics. Selected residual plots retain declared raw-unit text/status/engineering coordinates and derived QQ group/reference metadata; selections are empty. Generic Agent diagnostics contain only approved aggregate bins/curves/quantiles, never the display scatter/QQ arrays. Malicious nested row keys, probabilities, metric extras and private fields are stripped.

Actual save/restore/filter-edit tests forbid the analysis runner and verify unchanged stored results. Opaque evaluation_id links within-run views; it is not evidence of equal historical row membership. Invalid/unavailable/multiclass and denied-job cases retain settled errors. Derived diagnostic charts grant no source predicates.

## Existing evidence and inferential parameters

Assistant default results now receive the existing safe structured evaluation receipt and explicit method-specific confusion/loadings/coefficient/biased-importance tables. Assignment-bearing kmeans output remains excluded. Actual provider/API tests preserve90% one-sample, paired and Welch mean intervals and mapped Hotelling hypotheses. Receipts carry effect direction/names, complete N, pointwise confidence, SE/df and status/text. Selected public inference tables expose only their approved aggregates; unknown extras and covariance arrays are excluded. The thirty-feature99% interval provider run preserves every effect/bound/status within64k.

## New chart applications

Actual assistant apply/render/save tests cover missingness patterns and co_missing with all-missing columns, and PACF with a contiguous eight-row latest cohort from twelve source rows. Both chart families grant no outgoing selection columns and emit no derived predicates. Public scoped jobs preserve their policy/cohort/reference metadata while removing private provenance. These are transport/integration gates; scientific truth tables/PACF references and browser rendering belong to the respective owners' separate evidence.

## Real red-to-green QA corrections

- A twenty-class model with long but valid labels caused the ordinary tool-size error. Ordered labels now appear once in an explicit aggregate count-matrix receipt; large Agent tables use indices and preserve all confusion counts. The64k limit is unchanged.
- A target class named actual produced duplicate confusion columns and overwrote row identity. The source table now chooses a unique identity key; aggregate heatmap cells also recover older affected snapshots safely.
- Presence-only diagnostic selection previously accepted stale cross-method components; method guards now cover both discovery and selection.
- Misspelled saved-widget selectors previously silently selected the legacy default; actual save/public routes now reject them.
- Long numeric table text has an explicit scientific-display policy and per-table source/returned/omitted receipts, with a58k internal diagnostic reserve rather than a generic limit increase.

Provider and sharing grant/repository transport are replaced where needed; actual NumPy/sklearn computation, SQL loading, local jobs, HTTP routes, native chart construction and dashboard persistence execute. No browser run is claimed here. Product ownership remained classifier/supervised integration, pure diagnostic/approved-evidence helpers, agent/shared projections and the narrow dashboard analysis branch. No frontend/locales, shared legacy compute entrypoints, root documentation, staging, commit or push changes were made. The protected user-owned paths remain untouched.
