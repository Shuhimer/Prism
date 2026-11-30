# Chart inputs by purpose

**English** · [한국어](chart-inputs.ko.md)

| Purpose | Chart | Inputs and interpretation |
| --- | --- | --- |
| Compare values | Bar, horizontal bar, grouped bar | Categorical, numeric or time X and a Y measure. Grouped bars take a grouping column or additional measures. |
| Track change | Line, area, multi-line, stacked area | Numeric, categorical or time X and a Y measure. Add measures or a series group. |
| Compare composition | Stacked and 100% stacked bar | X, Y and group. A 100% stack requires nonnegative values and normalizes by the total for each X. |
| Show composition | Pie, donut, funnel, treemap, radar | Categorical X and a nonnegative Y measure. Time values can serve as category labels. |
| Show contribution | Waterfall, Pareto | Category and measure. Waterfalls also accept time X and accumulate signed contributions. Pareto sorts nonnegative magnitudes and displays cumulative share. |
| Compare measures | Bar and line combination | X, Y and secondary Y. Use a right-hand axis for a different unit. |
| Compare actual with target | Bullet | Categorical or time X, actual Y and a target measure. |
| Display a range | Interval band | Numeric, time or categorical X, central Y and supplied lower and upper bounds. The chart displays the bounds you provide. |
| Display published estimates | Forest | Item label, estimate and supplied lower and upper bounds. Optional reference at 0 or 1. Shows up to 500 valid source rows. [Inputs and interaction](../chart-analysis-reassessment.md) |
| Explore relationships | Scatter, bubble | Both coordinates can be numeric or typed dates/times. Bubble size is numeric. Color group is optional. |
| Locate concentrations | 2D density | Numeric or time X and Y, with 5–60 bins per axis. Each rectangle counts all valid coordinates inside it. |
| Inspect a distribution | Histogram | Numeric Y and 5–60 bins. |
| Compare distributions | Box, violin | Numeric Y and optional X group or time bucket. Violin also accepts a bandwidth. |
| Estimate density | KDE | Numeric Y, optional group and bandwidth. Zero bandwidth selects automatic estimation. |
| Find a cumulative proportion | ECDF | Numeric measure and optional comparison group. The result identifies full cumulative counts or a binned approximation. |
| Inspect missingness | Co-missingness | Select 2–8 columns for NULL patterns or 2–20 for a co-missing matrix. Check total, observed, finite and omitted counts. |
| Inspect partial autocorrelation | PACF | Regular order column and numeric measure. Yule–Walker/Durbin estimates use biased autocovariances and pointwise white-noise references. |
| Check distribution shape | Normal Q–Q | Numeric measure and optional group. Ranks and the quartile reference use the population. The displayed quantile count can be limited. |
| Show directed relationships | Network | Source and destination nodes and an optional nonnegative weight. Cycles and self-loops are retained. |
| Examine agreement | Bland–Altman | Matched numeric measurements A and B from the same subjects. Full-data mean difference and limits of agreement are separate from the displayed point count. |
| Compare two measures | Dumbbell | Category and two measures. Both means use the same rows with a complete pair. |
| Compare joint proportions | Mosaic | Two distinct categorical columns. Each tile's area represents its share of all valid rows. |
| Inspect autocorrelation | ACF | Unique, regularly spaced order and a numeric measure. Set maximum lag, contiguous window and calendar or elapsed interval. |
| Display task intervals | Gantt | Date/time start and end, task name, optional resource. All accepted intervals are retained as you scroll through tasks. |
| Track rank | Bump | Numeric or time order, group and numeric aggregate. Ties use competition ranks. Missing values break the line. |
| Show an OHLC series | Candlestick | Unique date/time X and already calculated open, close, low and high for one series. |
| Compare correlations | Correlation heatmap | 2–20 numeric dimensions. Cells show Pearson correlation. |
| Compare grid aggregates | Aggregate heatmap | Categorical, numeric or time X, row grouping column, Y measure and aggregation. |
| Show flow or hierarchy | Sankey, sunburst | Sankey uses source X, destination group and nonnegative weight Y. Cycles are unsupported. Sunburst takes 2–4 ordered hierarchy levels and Y. |
| Compare by day | Calendar heatmap | Date/time X, Y and display time zone. Daily aggregation, up to three calendar years. |
| Explore multiple variables | Parallel coordinates, scatter matrix | Select numeric or temporal dimensions, 2–8 for parallel coordinates and 2–5 for a scatter matrix. |
| Map points | Geographic scatter | Longitude X (−180 to 180), latitude Y (−90 to 90) and optional size. Uses an offline world map. |

Existing line and area configurations open as a single series. To split by group, choose **Series mode → Group series**. Use additional measures or a grouping column, one at a time. For measures in different units, use a combination chart or separate charts.

[Chart builder](../charts.md) · [Time and relationship calculations](time-and-relationship-charts.md) · [Distribution calculations](distribution-charts.md)
