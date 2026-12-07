# Run an analysis and read the results

**English** · [한국어](analytics.ko.md)

From a dataset, start with **What do you want to learn?** to open the [Analysis guide](analysis-guide.md). A shortcut supplies an initial goal, then you confirm design and input roles. If you already know the method, go directly to the corresponding family under **Analysis**. [Method catalog](analysis-methodology.md)

![Descriptive statistics with a result interpretation and source-order columns](../images/en-guide/analysis.webp)

## Set up a run

1. Choose the dataset and family. Hover over a method or navigate with the arrow keys to preview its purpose while keeping the current setup. Click or press Enter to select it. Open the analysis steps if you need procedural guidance.
2. Set required roles first (such as target, grouping, event, duration or order) and then measurements/predictors. Descriptive statistics supports selecting all numeric, date and text columns together.
3. Read the displayed model defaults and evaluation settings. Additional optimization/reproducibility parameters may appear under **Optional model settings**. Choose a [processing scope](analysis-scope.md). Next to **Run analysis** inspect readiness. Select an outstanding requirement to go to the control or validation message. Disabled methods and columns explain the reason. Retry a failed validation query.
4. Select **Run analysis**. View queued/running state and elapsed time in results. Wait or use **Cancel task** when cancellation is supported before changing the run.

## Handle missing observations without leaving the task

If preflight succeeds and the method already excludes missing observations as required, run directly. To explicitly define the population or fill missing values, expand **Prepare missing values** in analysis settings. Choose up to 50 columns, including columns outside the current roles with **Show all dataset columns**. Drop rows with missing values in any selected column, or impute numeric means or medians.

**Create prepared dataset and continue** preserves the original, prepares the new dataset, transfers your method/settings and validates them again. Check before/after row counts, selected scope and columns, then run manually. Drop rules recognize blanks, whitespace and nonfinite numeric values. Imputation uses finite values across the dataset; all-missing columns can remain missing. Using full-dataset imputation before holdout or cross-validation can leak evaluation information. Estimate predictive preprocessing on training observations where needed. [Preparation workflows](data-preparation.md)

## Automatically select relevant columns

Automatic selection considers the complete stored, versioned column profile (type, distinct count, valid count and spread), role requirements and the method's feature limit. Adjust how many columns to use when supported. Review the proposed combination, explicit exclusions and preflight response. Known incompatibilities have reasons. A variable's statistical variation alone does not determine its business meaning, establish independence or exclude target leakage. Descriptive statistics can select the entire schema. Feature screening with mutual information supports all eligible numeric candidates or a narrower selection. [Input selection reference](reference/analysis-input-selection.md) · [Model parameters](model-parameters.md)

## Read the result

| Question | Look for |
| --- | --- |
| What was actually analyzed? | Source/used/excluded counts, sampling policy and eligible range. Per-column runs can have different valid counts. |
| Which group differs, and by how much? | Group means and counts, observed difference, interval and group order for Welch t and ordinary/Welch ANOVA. Expand the group list when there are five or more. |
| How does each distribution look? | Q–Q and ECDF show the selected column's figure first. Click a name in **Result column** to update the same figure and interpretation. |
| Which normality tests need a closer look? | The combined table shows raw and Holm-adjusted p-values. Inspect each column's Q–Q plot to locate departures. |
| Will predictions generalize? | Check training/evaluation evidence, the split and held-out error. Simulate changes to supported predictors separately. |
| What time range shaped the forecast? | Inspect first/last order keys, interval, time zone, used observations and excluded earlier rows in the forecast window. |

Descriptive results preserve source column order. For linear regression, read coefficient directions, units and numerical status/precision. Switch among recorded residual diagnostics without retraining. For classifiers check class balance and event direction. Statistics, projections and scenarios require interpretation in the original context. [Model diagnostics](diagnostics.md) · [Prediction simulation](reference/prediction-simulation.md)

## Publish a result

Choose the summary, figure, comparison table or selected column's detailed result, then **Send to dashboard** and place the new object. Saved analyses reopen under **Saved analysis runs**. A source refresh or dashboard filter does not refit a saved model. Run again and add the new result when you need evidence for a different population. [Dashboard authoring](dashboards.md)
