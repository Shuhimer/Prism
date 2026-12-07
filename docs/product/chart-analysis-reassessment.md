# Compare supplied intervals, groups and evaluation results

**English** · [한국어](chart-analysis-reassessment.ko.md)

## Display estimates and intervals

In Chart Builder, choose **Reported estimates with intervals**. Supply a label, estimate, lower bound and upper bound. Optionally add a reference at zero or one. Each source row has its own line, including repeated labels. Filter to at most 500 valid rows. The visual scrolls within this limit and does not silently sample.

Lower must be ≤ upper. Estimates outside the bounds are allowed. Inspect the data table for missing, nonfinite and reversed bounds. Use the original values alongside the axis offset/scale for very large or small numbers. Clicking selects all source rows with the same label, estimate and bounds. Row position is not an identifier. These are supplied intervals, not newly computed confidence intervals.

## Pairwise contrasts after Welch ANOVA

Choose a measurement, a grouping variable and the all-pairs mean contrast option. Each pair reports first group minus second, standard error, degrees of freedom, pointwise confidence interval and p-value. Holm adjustment spans all requested columns × group pairs, counting infeasible requests. Read raw and adjusted p-values together. Intervals are pointwise, not simultaneous Games–Howell intervals. Pair calculations do not require a significant omnibus result. Feasible pairs remain available when another group prevents the overall test.

Up to 30 measurements × 190 pairs (20 groups) gives 5,700 rows. The virtual table retains reasons for unavailable contrasts. Sending a table to a dashboard references the existing run. The omnibus adjustment across columns and the adjustment across contrasts have separate families.

## Choose a classification event

After selecting target and predictors, inspect actual eligible classes and counts. **Positive class** sets the event for binary ROC, PR, Brier and reliability diagnostics. It changes the probability direction, leaving model fitting, threshold and evaluation cohort intact. Automatic uses the existing class order and records the event. Older saved runs need sufficient stored evidence to reverse the direction.

## Read distribution, survival and one-dimensional results

ECDF and normal Q–Q plots can describe a constant column or a single valid observation. A normality test has stricter observation and variation requirements. Counts and ranks precede display approximation. Inspect ECDF binning, any explicit sample and Q–Q reference-line availability.

Kaplan–Meier starts at time zero with survival one. Events precede censoring within ties, and the curve is right-continuous. Counts at risk, events and censored observations refer to the same cohort. Display limits are separate from estimation. Greenwood standard error alone gives neither a confidence interval nor evidence for independent censoring.

K-means, DBSCAN, Isolation Forest and LOF accept one feature. PCA permits one component. A one-dimensional chart places values or PC1 on the horizontal axis and uses zero vertically to draw a strip. PC1 explained variance ratio of 0.5 means 50%. Eligible models retain the same input dimension on saving and reuse.

## Choose the correct heatmap and scale

A correlation matrix compares numeric columns. An aggregate heatmap groups a measure by two categories, scales valid values relative to zero and distinguishes missing from observed zero. Read original values, numerical status, contributing rows and omitted categories in the table. Apply a category filter if showing only part of a composition would misrepresent shares.

Density curves and violins retain original groups and meaningful bandwidth units. Box plots distinguish total, displayed and omitted outliers and preserve both tails. Offset/scaled axes for large values retain original tooltip values. Unrepresentable stack totals are flagged, with observed nulls distinguished from absent category combinations.

For 2D density, a constant axis becomes a single observed-value strip. Clicking selects that value and the other axis's interval. Close, large values use a shifted origin while filters retain source units. Consult requested/effective bins, merged boundaries and counts in the data table. Linked filters can change the axis offset without changing stored selections. Density brushing maps back to source units where reliable. When exact Decimal offset boundaries cannot be recovered, use group clicks or source filters. [Chart inputs](reference/chart-inputs.md) · [Analysis catalog](analysis-methodology.md)
