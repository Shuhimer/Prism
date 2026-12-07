# How Prism chooses analysis rows

**English** · [한국어](analysis-scope.ko.md)

In **Analysis settings → Processing scope**, **Automatic** chooses a strategy that preserves the model's observation unit. Choose **All rows · stop above the method limit** to stop before execution if the exact calculation would exceed its budget. Existing saved `exact` requests retain that behavior.

| Analysis | Automatic processing |
| --- | --- |
| Descriptive statistics, OLS, Pearson correlation, Welch t, ANOVA | Server aggregation across all rows. Missingness is handled per column for summaries and per pair for Pearson. |
| K-means, PCA | Large datasets use MiniBatchKMeans or IncrementalPCA across eligible rows. Batch solutions can differ from Lloyd/SVD. |
| Normality | At most 10,000 valid values per column. Shapiro–Wilk p-values can be inaccurate above 5,000. Set an explicit sample of up to 5,000 if needed. |
| ECDF | Use all valid values unless there are over 5,000 distinct values or the loading budget is exceeded, then sample up to 5,000 rows. |
| Spearman | Sample the same observation rows and apply pairwise deletion. Check the pairwise observation counts. |
| Paired t, Wilcoxon, Kendall, Friedman, Hotelling | Preserve complete rows or matched blocks. |
| Mann–Whitney, Kruskal–Wallis, Levene, classification | Stratify complete rows by group/class. Proportional allocation retains small strata where feasible. Evaluation metrics refer to that sample. |
| Ridge, Lasso, Elastic Net, Huber, quantile, trees, boosting, SVR, PLS | Sample rows complete for predictors and target before train/holdout splitting. SVR and quantile regression use at most 10,000 rows. |
| DBSCAN, LOF, Isolation Forest | Detect clusters/outliers in the sample. DBSCAN and LOF use at most 10,000 rows. Reconsider neighborhood size, eps and contamination when changing sample size. |
| Association rules | Sample whole transactions. Rare patterns can be missed. |
| Kaplan–Meier, Cox | Sample subjects uniformly, keeping duration, event/censoring and predictors together. No event oversampling or latest-duration shortcut. Cox uses up to 20,000 rows. Verify independent subjects and censoring assumptions. |
| Autoregression, CUSUM, Pettitt | Use the latest contiguous observations by time/composite order, up to 100,000. Autoregressive tuning uses up to 20,000. Random sampling would break the order. |
| ruptures | Latest ordered window, up to 3,000 or 20,000 rows depending on algorithm/cost. Configure `change_points.window_rows`. [Change points](change-points.md) |

The usual nonstreaming loading budget is 100,000 rows. Automatic sampling requests 50,000 by default. The actual size is bounded by the requested maximum, model budget and eligible population. Parameter search also applies a 20,000-row budget. Scanning or sorting the original source can still take time.

## Choose a scope

Use **Automatic** to reduce the scope only when necessary. **Explicit sample analysis** takes the requested size up to the available observations and preserves group, pair or subject structure. **Latest ordered rows** is available for autoregression, CUSUM and Pettitt even below the cap. Supply complete, unique composite order keys. Use the dedicated window policy for ruptures. For dependent observations, choose a suitable time-series method or prepare independent units first. A setting alone cannot establish independence.

For example, on a 100,200-row dataset ECDF can use 5,000 rows. A normality run can use 10,000 observations for each dense variable but all 50 valid values of a sparse one. Its multiple-column comparison retains Holm correction. A Kruskal–Wallis run can use a stratified sample of 50,000, retaining a five-row group. An ordered CUSUM window can use the last 50,000 by `time → sequence`, with positions renumbered from one.

## Read the result

`automatic_selection` records the final strategy (`full`, `uniform`, `stratified`, `subject_uniform`, `pairwise_uniform`, `pairwise_all`, `valid_only`, `latest` or `per_column`), population, eligibility, selected rows, limits, excluded/unselected counts and sample seed. Uncomputed counts can be null. `source_rows` is the filtered population, `used_rows` the observations used, and `dropped_rows` includes all unused rows. Missing data is one possible reason. Independently analyzed columns each have their own counts.

```json
{"method":"normality","features":["pressure","temperature"],"execution_mode":"auto","sample_size":10000}
```

Saved results retain their original scope when shared or placed on dashboards. Filters and source refreshes do not automatically retrain them. The agent can read the selection metadata. SQL and Parquet paths load the selected input server-side. [Model settings](model-parameters.md) · [Running an analysis](analytics.md)
