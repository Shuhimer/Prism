# R01 — visual reasoning / scientific chart semantics

Baseline inspected: `0595787`,44 builder kinds/52 analysis methods. This is an independent needs review, not an addition quota. I find three concrete gaps worth peer selection; two should extend existing analyses rather than create more method IDs.

## Joint missingness patterns — new diagnostic purpose

`backend/app/features/datasets/quality.py:17` and `backend/app/polars_engine.py:225` expose marginal missing counts. The44-kind builder catalog has no joint missingness/intersection diagnostic. Equal marginal rates can conceal entirely different populations: A and B missing on the same rows versus disjoint rows. Correlation heatmaps, mosaic complete-pair counts and per-column histograms do not recover this information.

Propose an explicit **missingness-pattern/UpSet diagnostic**, selected columns rather than fabricated X/Y roles. Start with2–20 columns and a stated NULL-only policy; numeric NaN/Infinity require separate diagnostics or an explicitly selected nonfinite policy, never silent conflation. Aggregate the complete filtered source into a bitmask frequency table, include the all-observed pattern, and display bounded leading patterns with omitted-pattern AND omitted-row counts. A displayed residual aggregate must not masquerade as one exact intersection. No MCAR/MAR/MNAR inference or imputation recommendation follows from the plot.

Important interaction constraint: `query_models.py:8` supports only IN/range; an exact pattern generally requires both NULL and NOT NULL predicates. Initially disable pattern filtering, or explicitly label a missing-fields-only selection as a superset. Never claim that selecting its missing columns alone selects the exact pattern. Do not expand global filter semantics merely to make this chart clickable.

Cost is full SQL O(N×D), up to min(N,2^D) observed groups with DuckDB spill; a bounded client table does not bound aggregation cost. Measure high-cardinality patterns and repeated patterns separately before implementation gates. Small independent truth-table tests must verify pattern counts sum to N, disjoint/coincident missingness, all-present/all-missing, empty source and NULL versus NaN/blank handling. Render at most roughly30×20 intersection dots with an accessible table; privacy output remains aggregate-only.

## Held-out classification probability diagnostics — enhance existing three classifiers

`features/analytics/supervised.py:79–86` already computes held-out probabilities, accuracy/balanced accuracy/F1/log-loss, binary ROC-AUC and a confusion heatmap. Log-loss already scores probability quality, so another score alone is insufficient justification. What is missing is **where probability calibration fails** and **rare-positive precision/recall trade-offs**. Confusion counts at one threshold and ROC-AUC are not equivalents.

Add selectable reliability and precision–recall views on the SAME existing held-out y/proba/class ordering, retaining the confusion view. Fixed probability-bin reliability needs observed frequency, mean probability and bin N; empty bins are gaps, final endpoint closed. PR should expose average precision with its exact convention and prevalence baseline, not label trapezoidal PR area as AP. Brier score may accompany reliability; it needs no new analysis ID. Keep positive-class orientation explicit. Do not train a calibrator, select a threshold on the test set, refit the model or imply calibrated guarantees.

Cost beyond existing fit is O(H) reliability and O(H log H) probability ordering; calculate metrics before bounded display thinning. Tests: tied probabilities, class-order reversal,0/1 probabilities, imbalance, empty bins, unsupported/single-class evaluation status, same holdout fingerprint and untouched training/tuning. No individual y/proba arrays in agent/public receipts; expose approved aggregate curves/tables only.

## Residual diagnostics — enhance existing regressors, reuse renderers

`analysis.py:238` and `advanced_analysis.py:117` show actual-versus-predicted points; `regression_compare.py` provides shared-holdout metrics. These help assess prediction but do not directly expose residual mean/scale changing with fitted values or residual tail shape. Propose residual-versus-fitted and residual Q–Q views from the existing evaluation predictions, reusing scatter/QQ renderers rather than adding a new builder kind or estimator.

Define residual=actual−predicted, preserve the same holdout/training-evaluation receipt, compute complete evaluation diagnostics before display thinning, and preserve extreme residuals. Constant residuals are valid; engineering-scale subtraction must not overflow silently. Derived residual/reference axes cannot mint original-column source filters. These are descriptive model checks, not automatic heteroscedasticity/normality tests, causal claims or prediction intervals. Tests should cover training-evaluation labeling for tiny legacy OLS cohorts, holdout invariance, ±extreme differences, constants, bounded output and snapshot privacy. Cost is O(H) residuals plus O(H log H) QQ ordering on the existing bounded evaluation cohort.

## Deliberately not proposed

Ridgeline largely overlaps existing grouped KDE/violin; lollipop overlaps bars; a separate forest-style kind overlaps supplied intervals without a new estimand. Calibration should not become another standalone classifier, and residual QQ should not duplicate the just-added live QQ builder as a second chart kind. New inferential families can be assessed by inference/mining peers, but no method is required merely to match the three diagnostic needs above.

No product code changed in R01. Implementation ownership and final scope await actual peer exchange in R02/R03.
