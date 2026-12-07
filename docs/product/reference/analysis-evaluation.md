# Compare test results and evaluate predictive models

English · [한국어](analysis-evaluation.ko.md)

[Run analysis](../analytics.md) · [Input design and interpretation](../statistics-input-guide.md) · [Diagnostics](../diagnostics.md)

## Read results across columns

Normality, one-sample t, Welch t, ANOVA and Kruskal–Wallis evaluate each selected measure and display one **Column comparison** table. Check status and rows used first. A failed column retains its explanation and empty statistics/p-value.

- A range of 20–24 used rows means the smallest successful cohort had 20 and the largest had 24. Summing counts across columns would double-count shared source rows.
- Raw p-values refer to individual tests. For a family of selected columns also inspect Holm adjustments based on the number requested. Bootstrapped mean intervals are pointwise.
- Click a **Result column** for its Q–Q or ECDF chart. Open column details for group statistics and excluded groups. Export the full comparison as CSV or send it to a dashboard. [Group tests](group-tests.md)

Descriptive statistics uses each column's valid observations. Correlations require at least three jointly valid observations with variation for each pair. Unavailable pairs remain blank. Group tests exclude rows with a missing grouping value.

![A group-comparison result with the selected column and plot](../../images/en-guide/group-comparison-result.webp)

## Adjust result-chart axes

Open **Axis limits**. Ordinary numeric axes add 5% of the observed range at each end. Observations from 100,000 to 110,000 produce a default range of 99,500–110,500. Probabilities have meaningful fixed bounds; frequency histograms retain a zero baseline.

Enter a lower and/or upper X or Y bound and apply. A missing bound remains automatic. Time inputs use UTC; numeric limits do not apply to category labels. Reset to automatic to see the full data again. Manual bounds belong to the current result view. Dashboards start with automatic axes. [Plotly axis bounds](https://plotly.com/javascript/reference/layout/yaxis/) · [ECharts axes](https://echarts.apache.org/handbook/en/concepts/axis/)

## Identify where a score came from

Open **Evaluation evidence** on the result or dashboard widget for observation unit, split method, training/test N, actual holdout fraction and seed. A legacy run without evidence may not identify its evaluation design.

| Evaluation | Interpretation |
| --- | --- |
| Random holdout | Measures performance on rows excluded from training, assuming independent observations. Avoid ordinary random splits for repeated subjects or temporal dependence. Regression comparison requires an explicit independence declaration. |
| Chronological holdout | Trains on earlier and evaluates on later data. Autoregression makes one-step evaluation forecasts using actual history then available, and feeds predicted values back for future periods. |
| Training evaluation | Ordinary regression may evaluate on training data with fewer than 20 valid rows or an insufficient split. Use independent data to estimate performance on new observations. |
| Fit without validation | Cox can simulate survival from the fitted model. A validation count of zero means separate performance was not measured. |

Full-data OLS hashes values with the seed. Identical predictor/target rows land on the same side, so the actual split can differ from the request. Sampled runs use scikit-learn's random split.

## Compare parameters and metrics

1. Review parameters, holdout fraction and seed under **Model parameters and evaluation**. For example, change logistic regularization and iterations. [Method-specific parameters](../model-parameters.md)
2. Supported CV search fits preprocessing and candidates within training folds only. Compare 2–8 candidates across 2–5 folds on up to 20,000 training rows, keeping the holdout for final evaluation.
3. For ordinary regression, larger negative RMSE is better. Quantile regression minimizes pinball loss at the selected quantile. Classification compares balanced accuracy. Also inspect the confusion matrix, macro F1 and log loss. [Estimates and classification thresholds](../chart-analysis-reassessment.md)
