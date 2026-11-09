# Analysis input, result, and recommendation review

The sequential review finished all 97 methods in the canonical order from `backend/app/features/analytics/methodology.py:CATEGORIES`. Each method has three credited consecutive clean rounds, with actual SQL preflight, fit, result, and method-specific science checks. The report preserves the exact qualifying round IDs below.

**Accounting:** 291 credited model rounds total (65 methods × 3 carried through a narrowly scoped oracle-equivalence record, plus 32 methods × 3 run against the final review oracle). No qualification or generic test pass was counted as a formal round. Maximum actual model round ID was 12; the runner limit is 30 per method. The final review fingerprint is `8f10b6a02a52252b7d85871012b3f79666b7dbf972413b20708b2ed12e33540a`. The independently computed backend/UI production fingerprint is `dd1713e3a1534e7068a4701c5fbfef5fcef1dab7b886fe107b39381d465cc70b`.

The final review-oracle change corrected autoregression’s portable scenario contract and made typed temporal order a fitted probe for ordered methods. The production fingerprint stayed byte-identical. The appended equivalence record explicitly excludes 11 affected temporal methods from carry-forward: `seasonal_decompose`, `autoregression`, `arima`, `holt_winters`, `sarima`, `ets`, `prophet`, `garch`, `cusum`, `pettitt`, and `ruptures`. Those methods each completed three new rounds, with typed-time fits and science checks. The other 65 completed methods were carried forward only under the same production fingerprint and the explicit equivalence record in the temporary ledger.

The formal ledger contains four failed attempts traced to review-oracle assumptions, not model defects: QQ had two incorrect generic assumptions, autoregression’s lag coordinates were compared to the selected source-series column, and Prophet’s normalized UTC forecast timestamps were compared with the fixture’s naive timestamps. The ledger records three oracle-issue annotations (the QQ annotation covers both QQ attempts). None of the four attempts received clean-round credit. The final valid rounds follow those corrections. No additional product defect was found in the final formal pass. Earlier preparation surfaced the five product finding families below; those fixes were covered by focused regressions before the final review.

## Inputs and review scope

Each round built a fresh deterministic frame using `n = 180 + 20 × (round_id − 1)` and seed `901 + 1000 × (round_id − 1)`. The three rotating profiles exercised:

- 180 rows: complete numeric measures, text class/group/category roles.
- 200 rows: missing numeric measures, nullable boolean class/group/pair states, and a numeric four-level mixed group.
- 220 rows: shuffled column metadata, sparse target values, numeric class/group roles, text category states, and a text four-level mixed group.

All profiles also carried all-null, constant, sparse/extreme outsider, text, boolean, and date columns. Method cases adapt roles and valid minimum arity from the canonical catalog. Structurally exclusive cases (for example, paired tests, categorical pairs, survival, and forecast roles) were recorded as their proper contracts rather than forced into invalid single/multi fits. Allowed single- and multi-feature forms were fitted and checked.

Every formal round checked catalog-ordered feature candidates, candidate eligibility/reasons/ranking, recommendation selection from persisted full-column metadata, recommended-selection preflight, input type/date rejection, required-role overlap at original arity, duplicates according to each method’s contract, valid arity, and actual result sections. Ordered methods additionally fitted the date/timestamp-order variant each round; Prophet also had to reject numeric order input with a typed-date explanation.

The science checks are method-aware rather than one generic metric oracle. They include source/used-row accounting; nested p-value bounds; reference statistics for normality, correlation, grouped and paired tests; Holm-adjusted per-column result checks; finite confidence intervals and plot/table values; holdout and confusion-matrix conservation; forecast step/horizon/chronology; decomposition reconstruction; survival curve/event conservation; cluster-size conservation; and optimization objective/constraint evidence. Inference references use SciPy on the exact unsampled cohort; checks that cannot be mathematically applied to sampled results validate the declared scope/count semantics instead. These checks do not claim general predictive accuracy or prove model assumptions.

The audit exercised backend SQL preflight, analysis results, persisted-candidate recommendation output, and UI-facing recommendation contracts. It was not a browser screenshot or end-to-end rendered-page audit.

## Findings fixed before the formal pass

| Finding | Change and effect | Focused regression coverage |
|---|---|---|
| Active target/group/order roles could be treated as measurements. | Candidate screening excludes active roles and supplies an input-specific reason, while retaining them in their explicit request roles. | [`test_recommendation_role_overlap.py`](../../backend/tests/analytics/test_recommendation_role_overlap.py) |
| Recommendation minimums could fail to match an estimator’s executable row, feature, or parameter constraints. | Recommendations account for dynamic training windows, component counts, and complete-row requirements before selection. | [`test_recommendation_dynamic_contracts.py`](../../backend/tests/analytics/test_recommendation_dynamic_contracts.py), [`test_reassessment_catalog_roles.py`](../../backend/tests/analytics/test_reassessment_catalog_roles.py) |
| Joint recommendations could select collinear columns for Hotelling or mixed-effects methods. | Joint selection now refines bounded role-valid candidates for scaled rank and complete-cohort requirements while keeping eligible marginal candidates visible. | [`test_recommendation_joint_rank.py`](../../backend/tests/analytics/test_recommendation_joint_rank.py) |
| McNemar recommendations could select numeric decoys for boolean/text before–after inputs or mismatch the positive token/order. | Pair selection now preserves shared typed states and compatible explicit ordering/positive-category semantics. | [`test_recommendation_mcnemar_states.py`](../../backend/tests/analytics/test_recommendation_mcnemar_states.py) |
| LP/MILP recommendations could drop incomplete constraint columns or leave the objective/integer declaration inconsistent. | Recommendations retain complete constraint coefficients, respect row/scale bounds, preserve declared objective and integer variables, and explain when the user must configure a nonempty objective. | [`test_recommendation_optimization_constraints.py`](../../backend/tests/analytics/test_recommendation_optimization_constraints.py) |

These focused files cover regression scenarios; they are separate from the 291 recorded model rounds. General reusable test context includes [`test_column_selection_review.py`](../../backend/tests/analytics/test_column_selection_review.py), [`test_analysis_review_science.py`](../../backend/tests/analytics/test_analysis_review_science.py), and [`test_analysis_review_rounds.py`](../../backend/tests/analytics/test_analysis_review_rounds.py). The oracle-equivalence accounting guard also has a focused test in [`test_analysis_review_accounting.py`](../../backend/tests/analytics/test_analysis_review_accounting.py).

## Credited canonical rounds

“Oracle-equivalent” means the recorded rounds used the immediately prior review fingerprint, and are carried only because the ledger records an unchanged production fingerprint and explicitly lists the unaffected method. “Current oracle” means all three listed rounds were executed after the final review-oracle changes. The profile/frame seed is determined by the round ID formula above.

| Canonical category | Method | Credited consecutive round IDs | Evidence basis |
|---|---|---:|---|
| Descriptive statistics & distributions | `descriptive` | 10, 11, 12 | oracle-equivalent |
| Descriptive statistics & distributions | `qq` | 1, 2, 3 | oracle-equivalent |
| Descriptive statistics & distributions | `ecdf` | 1, 2, 3 | oracle-equivalent |
| Descriptive statistics & distributions | `distribution_fit` | 1, 2, 3 | oracle-equivalent |
| Exploratory analysis & correlation | `correlation` | 1, 2, 3 | oracle-equivalent |
| Exploratory analysis & correlation | `kendall` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `normality` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `ttest` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `paired_t` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `onesample_t` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `anova` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `chi_square` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `levene` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `mannwhitney` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `wilcoxon` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `kruskal` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `welch_anova` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `fisher_exact` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `ks_2samp` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `mcnemar` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `friedman` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `bootstrap_mean_ci` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `bartlett` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `dagostino_normality` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `anderson_normality` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `bayesian_mean` | 1, 2, 3 | oracle-equivalent |
| Statistical inference & tests | `hotelling` | 1, 2, 3 | oracle-equivalent |
| Regression models | `regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `ridge` | 1, 2, 3 | oracle-equivalent |
| Regression models | `lasso` | 1, 2, 3 | oracle-equivalent |
| Regression models | `elasticnet` | 1, 2, 3 | oracle-equivalent |
| Regression models | `polynomial_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `decision_tree_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `random_forest_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `knn_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `gradient_boosting_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `svr` | 1, 2, 3 | oracle-equivalent |
| Regression models | `xgboost_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `lightgbm_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `catboost_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `huber` | 1, 2, 3 | oracle-equivalent |
| Regression models | `quantile_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `pls_regression` | 1, 2, 3 | oracle-equivalent |
| Regression models | `bayesian_ridge` | 1, 2, 3 | oracle-equivalent |
| Regression models | `gam` | 1, 2, 3 | oracle-equivalent |
| Regression models | `mixed_effects` | 1, 2, 3 | oracle-equivalent |
| Regression models | `regression_compare` | 1, 2, 3 | oracle-equivalent |
| Classification models | `logistic_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `decision_tree_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `gaussian_naive_bayes` | 1, 2, 3 | oracle-equivalent |
| Classification models | `knn_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `random_forest_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `svm_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `gradient_boosting_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `xgboost_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `lightgbm_classification` | 1, 2, 3 | oracle-equivalent |
| Classification models | `catboost_classification` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `kmeans` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `agglomerative_clustering` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `dbscan` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `gaussian_mixture` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `minibatch_kmeans` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `hdbscan` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `birch` | 1, 2, 3 | oracle-equivalent |
| Cluster analysis | `spectral_clustering` | 1, 2, 3 | oracle-equivalent |
| Time series analysis | `seasonal_decompose` | 4, 5, 6 | current oracle |
| Time series analysis | `autoregression` | 5, 6, 7 | current oracle |
| Time series analysis | `arima` | 4, 5, 6 | current oracle |
| Time series analysis | `holt_winters` | 4, 5, 6 | current oracle |
| Time series analysis | `sarima` | 4, 5, 6 | current oracle |
| Time series analysis | `ets` | 4, 5, 6 | current oracle |
| Time series analysis | `prophet` | 2, 3, 4 | current oracle |
| Time series analysis | `garch` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `iqr_outliers` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `robust_zscore` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `isolation_forest` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `lof` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `hbos` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `one_class_svm` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `cusum` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `pettitt` | 1, 2, 3 | current oracle |
| Anomaly & change detection | `ruptures` | 1, 2, 3 | current oracle |
| Association & pattern analysis | `association_rules` | 1, 2, 3 | current oracle |
| Association & pattern analysis | `fpgrowth` | 1, 2, 3 | current oracle |
| Association & pattern analysis | `eclat` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `pca` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `truncated_svd` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `tsne` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `umap` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `kernel_pca` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `fast_ica` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `nmf` | 1, 2, 3 | current oracle |
| Dimension reduction & features | `mutual_information` | 1, 2, 3 | current oracle |
| Optimization & decision analysis | `linear_programming` | 1, 2, 3 | current oracle |
| Optimization & decision analysis | `mixed_integer_programming` | 1, 2, 3 | current oracle |
| Survival analysis | `kaplan_meier` | 1, 2, 3 | current oracle |
| Survival analysis | `cox_ph` | 1, 2, 3 | current oracle |

## Reproduction and evidence limits

From the repository root, the formal runner command is:

```bash
PYTHONPATH=backend .venv/bin/python tools/analysis_model_review.py --qualify --fresh-qualification
PYTHONPATH=backend .venv/bin/python tools/analysis_model_review.py --resume --max-rounds 30 --clean-rounds 3
```

The default ledger path is `/tmp/analysis-model-review/analysis-model-review.jsonl`; the prep-only ledger is `/tmp/analysis-model-review/analysis-model-review-qualification.jsonl`. These files are local run evidence and are intentionally not repository artifacts. A fresh run recreates all fits; `--qualify` performs no fits and never adds formal round credit. The current runner requires the preparation gate and stops on the first unreviewed failure.

The review validates this bounded, synthetic contract suite. It does not substitute for real-data calibration, external-domain review, browser-rendered UI verification, or broad benchmark comparisons.
