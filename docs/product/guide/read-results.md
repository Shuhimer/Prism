# Read your first analysis result

**English** · [한국어](read-results.ko.md)

Start with **Descriptive statistics** for an unfamiliar dataset. Counts, ranges, and typical values can help you decide what question to ask next.

## Run descriptive statistics

1. Select a dataset in **Data management** or **Explore data**, then open basic statistical analysis.
2. Choose **Descriptive statistics** and review the columns in analysis settings. The method proposes all columns, including text, in source order. Search by name or keep just the fields you want to compare.
3. Run the analysis. Read the interpretation in the results, then find each column in the table to check the underlying figures.

Each row in the [sample sales CSV](../examples/sales-demo-en.csv) is a transaction. Amounts are in millions of KRW. Mean sales are about **109.82**, and the median is **106**, the middle value when transactions are ordered by sales. The interpretation summarizes up to two columns first. If there are too few numeric measures with a mean and range, it describes distinct values instead. The table shows 1,440 valid values and four distinct values for `Region`, so every transaction records one of the four regions.

![Descriptive statistics and interpretation for the six columns of the sample sales dataset](../../images/en-guide/analysis.webp)

When the run finishes, the settings collapse and results can use the full width. Reopen analysis settings to change columns or options and rerun the same method.

## Compare Q–Q plots across columns

Run **Q–Q** under descriptive statistics and distributions. Prism initially shows the first valid column. On desktop, select a column on the left to update its interpretation and plot together on the right. Use the up and down arrow keys or Home and End to move between columns. With two or more results, search by part of a name and press Enter to select a match. Scrolling the list keeps the current result in place. The header's JSON export and dashboard action use the selected column; the result actions menu also offers **Column comparison** actions for the full batch.

Look for systematic departures from a straight line, particularly in the tails. Expand the column comparison table to check run status across columns. On narrow screens, the column list, plot, and interpretation stack vertically.

![The selected result column, its interpretation, and its Q–Q plot](../../images/en-guide/qq-result.webp)

## Check before drawing a conclusion

| Check | What to look for |
| --- | --- |
| Rows used and valid values | The total rows used can differ from the valid values in a particular column. A mean for a column with many missing values describes only part of the dataset. |
| Mean, median, minimum, maximum | A few exceptionally large transactions can pull the mean above the median. Inspect the distribution and the source rows. |
| Categories and distinct values | Confirm the expected number of regions or channels. Spelling or whitespace differences may split a category and need preparation. |
| Scope and input version | Check filters, sampling or full-data scope, and data version in the run details. This matters when comparing a saved result against refreshed data. |

## Compare mean sales across regions

Follow the [group comparison guide](../analysis-guide.md) to run Welch’s one-way ANOVA. Review each region’s valid transaction count and mean sale. The example has 360 transactions per region. Mean sales are **102.06** million KRW in the Capital region and about **117.59** million KRW in Honam. A dashboard of sales totals will report different numbers.

![Welch analysis comparing the mean sale and valid transaction count in each of four regions](../../images/en-guide/group-comparison-result.webp)

A small p-value (p < 0.001 in the example) indicates that the data are difficult to reconcile with equal mean sales across all four regions. To report a particular pair, configure a pairwise mean contrast and inspect its result. Ordinary one-way ANOVA and the independent two-group Welch t-test also report means and valid counts for the groups used.

On large displays, zooming out fits more method cards and table rows. Charts and tables sit side by side when space permits. Narrow panels stack settings, results, and prediction simulation inputs. Scroll horizontally inside a wide result table to see more columns.

## Choose the next question

- **Compare groups.** Decide whether the groups are independent or contain repeated measurements on the same subjects. Choose the grouping and measurement columns. If small groups are excluded, check the included count and reason. [Choose a test](../analysis-guide.md)
- **Check normality.** Select multiple numeric columns for a normality test. Pick a result row to inspect its diagnostic plot and valid observation count. Returning to the comparison table preserves sorting, filters, and scroll position. [Analysis inputs and outputs](../statistics-input-guide.md)
- **Predict a value.** Identify your target and predictors and check the evaluation method. In supported models, add simulation variables, vary their values, and compare the prediction with the baseline. This comparison alone does not establish causality. [Prediction simulation](../analytics.md)
- **Report a result.** Send the result to a dashboard and place its unplaced widget. The widget shows the saved run. Rerun the analysis to use newer data. [Result scope and reuse](../result-contracts.md)

[Model parameters](../model-parameters.md) · [Processing limits](../analysis-scope.md) · [User guide](../user-guide.md)
