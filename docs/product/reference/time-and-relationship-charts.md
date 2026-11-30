# Time-series and relationship charts

English · [한국어](time-and-relationship-charts.ko.md)

[User guide](../user-guide.md) · [Chart and analysis methods](../chart-analysis-expansion.md)

Choose OHLC for prices, bump charts for ranks, Gantt for intervals and networks for directed links. For regularly spaced observations, use autocorrelation and classical seasonal decomposition to investigate serial structure.

## Candlestick (OHLC)

Select one asset or series before plotting. Assign a native date/time column and precomputed open, close, low and high columns. Each timestamp must be unique, with low ≤ min(open, close) ≤ max(open, close) ≤ high. No implicit asset merging or time aggregation occurs.

The default shows the latest 5,000 valid candles in chronological order. Set the display limit from 1 to 20,000. The entire filtered source is checked first, including duplicate timestamps before the displayed window. The OHLC data table gives exclusions and the number of older valid candles outside the window. Dates retain their UTC calendar date; timestamps use the selected IANA zone for axes and tooltips. Clicking a candle selects its timestamp. Direction is decided in native precision. Read precision warnings for differences that merge in Float64.

## Bump ranks

Assign numeric or temporal order X, a comparison group and a numeric measure. Temporal order can use native timestamps or buckets. Numeric order uses original values. Aggregate by mean, sum, min, max, median or valid count; rank high-first or low-first. Ties use competition ranking (1, 1, 3). Missing group/period values create gaps.

The chart aggregates the full filtered population with up to 20 groups, 500 periods and 10,000 cells. Above budget, filter groups or dates or choose a coarser bucket. Rankings do not silently truncate to top groups or recent periods. Clicking filters the **original period and group**, rather than applying the derived rank to a measure.

## Gantt intervals

Assign native date/time start X and end Y, task name and optional resource. Correct missing or reversed endpoints in preparation. Equal endpoints mark a milestone. Separate rows with the same task name stay separate.

Up to 2,000 intervals from the full filtered data are displayed. Scroll within the task list to see more lanes. Reduce the time, task or resource scope if over the limit. Clicking selects every matching native start/end/task/resource tuple, including duplicates.

## Directed networks

Choose source X and target columns. Edges count relationships, or sum an optional finite nonnegative weight. Zero weights, cycles, reciprocal edges and self-links are retained. Fix invalid weights or missing/nonfinite node values with preparation or filters. Typed text, Boolean and numeric node codes preserve identity and native precision.

Up to 100 nodes and 1,000 aggregated edges from the full filtered population are supported. Apply source filters if over budget. Circular layout distance does not measure strength or causation. Click an edge to filter its original source/target intersection; click a node for information about that node.

## Autocorrelation (ACF)

Choose one unique, complete order column and one numeric measure at regular intervals. Lag is measured in observation intervals. Maximum lag defaults to 40, configurable up to 1,000 and displayed up to N−1. A nonconstant series has autocorrelation 1 at lag 0. A constant series has undefined autocorrelation.

Choose regular elapsed-time or calendar grid and verify the selected zone, especially for monthly or daily grids. Missing observations or irregular spacing in the selected window are not interpolated or silently dropped. Auto, Full and Last contiguous window operate on up to 100,000 consecutive observations. Inspect period and N; rows are not randomly sampled.

The reference band is an approximate pointwise white-noise benchmark across lags. It is neither a simultaneous test nor a forecast interval. Lag bars cannot be mapped back to original records for dashboard filters. Recomputing after another widget filters a period still requires regular spacing.

## Classical seasonal decomposition

Use the moving-average decomposition to inspect observed series, trend, seasonal component and residual. Select one numeric measure and one regularly spaced order column. Set observations per period from 2 to 10,000 (default 12). Seven means a week for daily data but seven hours for hourly data. Two full periods are required; fewer than three triggers a stability warning.

Additive uses observed = trend + seasonal + residual. Multiplicative uses their product and requires positive observations. Choose observed/trend, seasonal or residual for the chart. Multiplicative seasonal/residual ratios are dimensionless and use separate axes from observed units. The component table contains every series.

Window, zone, grid and up to 100,000 observations determine the analysis cohort. Changing the displayed component only changes presentation. Edge trend/residual values remain missing where a centered moving average is undefined. Send the selected chart or table from the saved run to a dashboard.

[statsmodels ACF](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.acf.html) · [Classical seasonal decomposition](https://www.statsmodels.org/stable/generated/statsmodels.tsa.seasonal.seasonal_decompose.html)
