# Inspect data quality and model diagnostics

**English** · [한국어](diagnostics.ko.md)

Use the diagnostic selector above a saved result to investigate a particular failure mode. Switching views keeps the fitted model and evaluation population unchanged.

## Missingness and time dependence

In Chart Builder, **Co-missingness** accepts columns directly. **Missingness patterns** compares exact combinations of 2–8 columns, including fully observed rows. Counts distinguish displayed and omitted patterns. **Co-missing matrix** compares pairs across 2–20 columns. Diagonal counts describe missing values in one column. The table gives joint observations and denominators. Pairwise completeness does not establish that all columns were observed together.

This is a server aggregate of stored NULLs across filtered rows. Blank strings, NaN and infinities can have different meanings, and original spellings converted to NULL during import are unavailable. Cost increases with rows and selected columns. The visual accepts incoming native filters but cannot express arbitrary null/non-null combinations as outgoing filters. Use domain knowledge when considering MCAR, MAR, MNAR or imputation.

**Partial autocorrelation (PACF)** measures lag relationships after accounting for intervening lags. Choose a unique regularly spaced order and numeric measurement. The contiguous window supports up to 100,000 observations. Default maximum lag is 40, bounded by 1,000 and window size minus two. Specify a valid calendar or elapsed-time grid. Random sampling, silent deletion and interpolation cannot establish regularity. Estimates use fixed-denominator autocovariances and the Yule–Walker/Durbin–Levinson calculation. Approximate pointwise white-noise bands aid interpretation. Check status for constant/singular signals. A lag has no single corresponding source row for filtering.

## Mean tests and multivariate reference values

Choose a confidence level for a one-sample, Welch or paired t-test. Check group order (or first variable minus second), used pairs/observations, standard error and degrees of freedom. Paired tests use both valid measurements from the same row. Separately computed column intervals are pointwise. Wilcoxon rank inference and Bland–Altman agreement limits address other questions.

For one-sample Hotelling T², use a shared reference mean or exactly one finite value per selected variable, e.g. blood pressure 120 and cholesterol 200. Mapping follows names even if reordered. Remove reference values for unselected variables. Check observations exceed variables, covariance rank/conditioning and the actual reference vector. A singular matrix is not silently replaced by a pseudoinverse. Consider independent observations and multivariate normality for the conventional F test.

## Binary classification

Choose **Default result** for the confusion matrix, or inspect:

| Diagnostic | What to read |
| --- | --- |
| Probability reliability | Mean predicted probability, observed positive fraction, counts per fixed bin and Brier score |
| Precision–recall | Precision/recall trade-off, average precision (AP) and positive prevalence |
| ROC | False-positive and true-positive rates and ROC AUC |

Confirm the event class and evaluation count. Empty bins stay empty. AP uses its own summary, distinct from a trapezoidal PR integral. Statistics use the full evaluation cohort, while the plotted points may be reduced. These plots neither refit a calibration model nor tune a classification threshold. Multiclass results require explicitly supported diagnostics.

## Regression

Residuals are **observed − predicted**. Use **Residuals versus fitted** to examine changing direction or spread, the residual histogram for counts and shape, and **Residual Q–Q** to inspect tails or asymmetry. Compare these with observed-versus-predicted values and check whether the result uses a holdout or a small training sample. Streaming SQL regression can calculate aggregate diagnoses without loading all source rows into Python. An unavailable diagnostic reports its reason. A residual plot alone does not prove normality, equal variance or causation.

## Sharing and numerical range

Store the selected summary, figure or table on a dashboard. A saved result retains its original evaluation evidence. Filter changes or opening an older result do not create missing diagnostics through retraining. The agent has access to permitted aggregate evidence such as evaluation design and counts, confusion matrices, loadings, coefficients and importance. General summaries omit individual prediction arrays, IDs and model internals.

Extremely large or small finite values can exceed the representable range in intermediate statistics. Inspect numerical status alongside the original units. Prism can enrich an older cached profile once and reuse it. An unrepresentable statistic does not imply the source values were missing.
