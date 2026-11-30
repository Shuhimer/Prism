# Distribution and category comparison charts

English · [한국어](distribution-charts.ko.md)

[User guide](../user-guide.md) · [Chart and analysis methods](../chart-analysis-expansion.md)

Use ECDF and normal Q–Q to inspect distributions. Use dumbbells and Bland–Altman to compare two measurements in compatible units.

## Empirical cumulative distribution (ECDF)

Choose a numeric measure and optional comparison group. X is the measured value; Y is the fraction of valid observations in the group at or below it. At 0.8, 80% of valid observations are at or below X. Click a point to filter the cumulative range or drag to select a measurement interval.

Up to 12 groups are supported, including a missing group. Through 5,000 total displayed coordinates the chart shows the exact cumulative distribution in Float64 coordinates. Above that it aggregates **all valid rows** into 5–60 common bins and identifies the approximation in axes/tooltips. The denominator excludes missing and nonfinite measures. Large integers and decimals can map to the same Float64 coordinate; check precision warnings.

## Normal Q–Q

Look for systematic deviations from the reference line to explore tails and skewness. Use the analysis menu for a normality test and p-value. Choose a numeric measure and optional group. Hazen plotting positions use ranks from all finite native values and the group reference line uses full-cohort type-7 quartiles. Up to 12 groups and 20,000 displayed quantiles are allowed, default 5,000. Thinning retains both tails and original ranks. Computing those ranks can still require a full source scan and sort.

Click a point to filter all rows tied on its original measure and group. Brushing the theoretical axis and clicking the reference line cannot form source filters. A single observation has no reference line. A constant group has a horizontal diagnostic. Native selection precision for large integers/decimal can exceed plotted Float64 precision.

## Dumbbell

Choose category, starting measure A and ending measure B. Endpoints are means of the **same rows with both A and B valid**. Difference is B−A. Use compatible units. The chart compares descriptive means and does not compute significance or confidence intervals.

The server aggregates all filtered rows, up to 200 categories. A category with no valid pair is omitted and counted in exclusions. Clicking a category selects all source rows for that category, including those missing a measure. Read the result status for unrepresentable numeric differences.

## Bland–Altman agreement

Use measurements A and B on the same subject in compatible units. X is their mean; Y is **B−A**. From all valid pairs the chart computes mean difference and the standard deviation of differences to draw default 95% limits of agreement. Decide whether the limits are operationally acceptable. Check independence, approximate normality of differences and changing scatter with magnitude. Limits of agreement describe individual differences, not uncertainty about the mean.

The default displays up to 5,000 representative pairs. All-points mode supports up to 20,000. Separate displayed count from full summary N. Click a point to filter on the intersection of its original A and B values. Both plotted coordinates are derived, so use point selection for dashboard interaction.

## Mosaic

Choose two distinct categorical columns. Strip width shows the first category's share; tile height shows the conditional second-category share. Their product, tile area, is the proportion of **all jointly valid rows** in that cell. No numeric Y or aggregate is required. Click a tile to filter the intersection. Tooltips show frequency, overall share and within-category proportions. Open the virtual mosaic table for rare or zero cells.

Each axis accepts 1–20 levels, up to 400 cells. Counts cover all filtered rows valid on both categories, excluding missing or nonfinite numeric codes. Color identifies categories rather than significance or residuals.

[SciPy ECDF](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ecdf.html) · [statsmodels mean-difference plot](https://www.statsmodels.org/stable/generated/statsmodels.graphics.agreement.mean_diff_plot.html)
