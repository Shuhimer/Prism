# Model settings and hyperparameter experiments

English · [한국어](model-parameters.ko.md)

In **Analysis settings → Model parameters and evaluation**, change the parameters and run the analysis again. Frequently used controls are visible immediately. Expand additional settings or evaluation/reproducibility for less common options, holdout and seed. Only controls used by the current path appear.

Enter numeric values directly. An empty or out-of-range input disables Run until validation succeeds. Unsupported combinations show a reason before execution. Where the SDK bounds a value (e.g. LOF neighbors or observations per isolation tree), the UI explains the adjustment and records the applied value. Compare current values to defaults in the change summary. **Reset model settings** retains the dataset and primary inputs.

## Common controls

| Method | Controls |
| --- | --- |
| OLS | Forward, backward or stepwise selection, pairwise interactions, holdout, seed. Default uses all main effects without interactions. |
| Ridge, Lasso, Elastic Net | Regularization α, Lasso/Elastic Net iteration cap, Elastic Net L1 ratio, holdout and seed |
| Huber and quantile regression | α, Huber ε and iterations, target quantile, holdout and seed |
| Random forest regression/classification | Trees, depth, minimum leaf/split size, candidate features, bootstrap, classification weights, holdout and seed |
| Histogram gradient boosting | Learning rate, iterations, depth, leaves, minimum leaf size, L2, classification weights, holdout and seed |
| Logistic classification | Inverse regularization C, solver (lbfgs default), tolerance (0.0001), iterations, class weights, holdout and seed |
| SVR | C, ε, rbf/linear/poly/sigmoid, gamma (scale/auto/numeric), degree, coef0 for poly/sigmoid, iteration limit, holdout and seed |
| PLS | Components, holdout and seed. Default at most two components and no more than the predictor count. |
| PCA | Components, decomposition solver (auto default) or batch size for incremental execution |
| K-means | Clusters, Lloyd (default) or Elkan, random or k-means++ initialization, restarts, iterations, tolerance and seed |
| Large MiniBatchKMeans | Clusters, initialization, seed, batch rows and full passes. The partial_fit path does not apply Lloyd iteration, restart or tolerance controls. |
| DBSCAN | eps, minimum samples, Euclidean/Manhattan/Chebyshev distance, neighbor search (auto default), tree leaf size |
| LOF | Neighbors (at most rows − 1), contamination, distance, neighbor search and tree leaf size |
| Isolation Forest | Trees, contamination, seed, observations per tree (bounded by training rows), feature fraction and bootstrap |
| Autoregression | Lags, forecast horizon, Ridge α, chronological holdout and parameter-search seed |
| Cox | L2 α, iterations and survival horizon for simulation |
| Association rules | Minimum support, confidence and maximum itemset size |
| ruptures | Algorithm, cost/kernel, penalty/break count, segment length, jump and standardization. [Change points](change-points.md) |
| Statistical tests and correlations | Method-specific quantities such as reference mean, group, pair, Pearson or Spearman |

## Select variables and interactions in OLS

1. Choose a target and candidate predictors. No selection fits all supplied predictors.
2. Forward selection starts at the intercept and adds terms. Backward elimination starts with the full model and removes terms. Stepwise considers both. Each step selects a candidate that lowers training BIC.
3. Enable pairwise interactions for 2–8 numeric predictors. Prism considers all pairs and retains both main effects for any selected product. For example, model an advertising effect that varies with price.
4. Review coefficients, adopted terms and the BIC path. Simulations take original predictor inputs and recompute products. Evaluate predictive performance on separate data. Selection can change with the sample or seed and does not establish causation.

[Minitab stepwise regression](https://support.minitab.com/en-us/minitab/help-and-how-to/statistical-modeling/regression/how-to/fit-regression-model/perform-the-analysis/perform-stepwise-regression/) · [JMP stepwise regression](https://www.jmp.com/support/help/en/19.2/jmp/overview-of-stepwise-regression.shtml)

## Additional settings for tests and mining

Levene centers on the median (default) or mean. Wilcoxon and Mann–Whitney offer two-sided (default) and one-sided alternatives and continuity correction. Wilcoxon uses first column minus second and supports zero-difference handling. Mann–Whitney uses groups in ascending name order. Decision trees support split strategy and minimum split size; Gaussian mixtures support initialization choices. Kernel PCA shows degree/offset according to kernel. FastICA exposes algorithm and contrast, NMF its solver and tolerance.

Full large-data PCA and K-means train incrementally. Choose a sample to use ordinary decomposition or Elkan. PCA seeds affect randomized solvers; neighbor leaf size applies to tree searches.

## Catalog parameters and effective values

Send only method-specific keys in `algorithm_parameters`, for example:

```json
{"method":"decision_tree_classification","algorithm_parameters":{"max_depth":6,"criterion":"gini"}}
```

Defaults may be omitted. Unknown keys or out-of-range values fail validation. See `/api/analysis-runs/catalog` for current keys, types, defaults and limits. The catalog covers tree, neighbor and kernel controls, polynomial degree, Bayesian priors, boosting settings, mixed-model iterations, BIRCH threshold and batches, embedding dimensions, perplexity and distances, anomaly thresholds and nu, test confidence levels, priors and repetition counts, FP-Growth support and item caps, time-series orders, seasonal period, forecast horizon and LP/MILP objective, bounds and timeout. BIRCH limits its inputs to 2,000 rows to bound memory.

New catalog methods do not automatically run cross-validation tuning or create full-row inference assets. Supported supervised methods can store up to 8 MB of JSON prediction state in the saved analysis for scenarios, sensitivity curves and two-variable surfaces. This is separate from retaining a trained model. Always check the [analysis scope](analysis-scope.md), especially when interpreting DBSCAN/LOF settings or evaluation metrics from a sample.

Expand **Applied model settings** to see actual estimator and SDK values, including the selected final estimator after tuning. Incremental fits show actual batch sizes and passes. UI, API and agent use the same `parameter_controls` catalog. Requested values are in `AnalysisConfig.hyperparameters`, applied values in `applied_parameters`.

## Example experiments

- Fit gradient boosting to numeric predictors x, z, w and target y, learning rate 0.17, 150 iterations, 7 maximum leaf nodes and L2 of 0.4. Compare holdout metrics, plots and saved settings.
- Try SVR with poly, gamma 0.3, degree 2 and coef0 of 0.2. A linear kernel hides irrelevant settings. All four kernels use corresponding predictions in saved simulations. Legacy RBF state is supported. Inspect convergence warnings.
- Select three features and three PCA components. The chart shows PC1/PC2; explained variance and loadings include PC3. Retained inference output includes `analysis_PC3` with the normal collision-safe prefix rules.

## Search and resource constraints

Supported regression, classification and autoregression models can search a bounded subset of candidates using training folds. The final holdout remains separate. Gradient boosting iterations and tree counts cap at 200, tree depth at 12, PCA at 10 components and at most the feature count. SVR iterations default to 10,000 and cap at 50,000. Large gamma and high degree can affect numerical stability. Batch execution defaults to 8,192 rows (128–32,768); MiniBatchKMeans accepts 1–10 full passes. These are service resource limits.

Dashboards and simulations refer to saved runs. Refit after changing parameters and send the required result to the board. Optional model retention retrains on a fixed source snapshot after evaluation, so the retained and evaluated estimators may have different training observations.
