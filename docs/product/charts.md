# Choose a chart and configure its axes

**English** · [한국어](charts.ko.md)

Open **Visualization → Chart Builder**. Select a dataset, choose a type in the gallery and inspect the preview beside **Chart settings**. Change axis assignments and aggregation under **Data mapping**. The dashboard chart editor follows the same sequence. [Chart inputs by purpose](reference/chart-inputs.md) · [Multiple charts](guide/multiple-charts.md)

![Chart Builder gallery, chart preview and data mapping controls](../images/en-guide/chart-builder.webp)

## Select columns and chart types

Start with a question: compare categories with bars, follow time with a line, inspect a relationship with a scatter plot, or inspect one distribution with a histogram. Search the gallery by name or purpose. The catalog describes required types, role counts, optional encodings and supported time axes. Known schema incompatibilities have explanations; incomplete metadata alone does not rule a chart out.

Under each eligible X or Y field, click a column to update the chart immediately. Up to five eligible neighbors appear around the selection. Arrows step through all candidates, and typing into the selector searches even very wide schemas (up to 100 choices per page). The quick lists default to **vertical**. The layout button beside **Quick column selection** switches both axes to horizontal and remembers the choice in this browser.

**Recommended columns** shows a proposed mapping based on cached type, distinct count, coverage and variation; **Auto-configure** applies an available change. Check business meaning, units and specific roles (e.g. intervals, targets, OHLC). Points require numeric or supported temporal coordinates. Size, bounds and prices require numeric values. Network nodes and Q–Q group fields are scalar categories. Convert date strings to date/time first. Use preview validation to diagnose incompatible inputs before saving.

### Mapping and preview shortcuts

Correlation heatmaps accept 2–20 numeric fields, parallel coordinates 2–8, scatter matrices 2–5 and hierarchies 2–4. Where supported, add up to six measures instead of a series group. The gallery starts with bar, line, scatter, histogram, box, pie and donut. Arrow keys preview and Enter selects. Use the compatible-types switch to narrow the gallery. The **?** beside Data mapping lists the required roles, and the **?** beside the preview title explains how to read the current chart. A COUNT aggregation needs the column to count. New chart titles follow the type and mapping until you give the chart a custom title.

Choose **Swap X and Y** on a valid single scatter, bubble or 2D density chart to exchange coordinates, axis bounds and reference lines. The new X interpretation becomes automatic. For categorical single bars, use the preview shortcuts to change orientation or rank by aggregate value. Those actions preserve the category, measure, aggregation, filter and corresponding reference lines. Bar labels can sit inside the bar or beyond the tip, following the sign of the value. Stacked labels remain inside segments. Overlapping labels can be hidden.

Re-selecting the current chart type keeps the mapping. Title/color changes reuse the current result. Data, version, mapping, aggregation and filter changes require a new result before sending it to a dashboard. Open **Source data preview** separately for a table with its own filters and sorting. Image exports retain the zoom and visible series of the chart.

## Time variables and overlays

Select a typed DATE, TIMESTAMP or zoned timestamp and set X interpretation to **Automatic** or **Time**. An explicitly categorical axis treats each label as a category. Aggregate charts can group by original timestamp, hour, day, week, month, quarter or year in an IANA zone such as `America/New_York` (default UTC, saved with the chart). Scatter, bubble and 2D density retain individual time coordinates; scatter also accepts a time Y axis. Selecting a bucket sends its actual half-open interval [start, end) as a filter.

Naive timestamps use UTC. DATE values keep their calendar day and do not shift when the zone changes. Calendar-day buckets can have different elapsed lengths across daylight-saving transitions.

For **Scatter**, enable the line joining **mean Y by X** to show a trend for each group where at least two distinct X values exist. It summarizes the displayed sample in sampled mode. For a different measure on the right axis choose the combo chart (bar or scatter + line) and choose points for the primary measure. Both series use the selected aggregation. Check the units independently.

**Multiple charts** repeats one X with several Y measures in separate cards. The X interpretation, time zone, aggregation unit and filters are shared. Set charts per row or send one/all cards to a dashboard. Use multiple measures on one chart for compatible units. [Multiple-chart walkthrough](guide/multiple-charts.md)

## Style a chart for presentation

Under **Advanced settings → Chart display**, choose automatic, 0°, 45° or 90° category labels. Use 45° for long names and keep the legend visible when color identifies series. Grid lines and legends can be hidden independently. For vertical or horizontal category bars, the optional mean reference line averages the finite displayed bars equally, including zero and negative bars. It excludes missing bars. This differs from a source-row-weighted mean.

## Data and display limits

- Aggregates use filtered server data. Composite charts and temporal aggregation can use the DuckDB spill path; many existing charts use Polars. Limits are generally 500 groups (calendar 1,000) and 30 series. Narrow the filter or coarsen time bins when the limit is exceeded, especially for percentage compositions.
- Scatter/bubble can sample (default 5,000) or display all valid coordinate pairs. A sample larger than the number of eligible rows takes all eligible rows. The individual-point budget defaults to 200,000, configurable with `PRISM_CHART_MAX_FULL_POINTS` or Helm `runtime.chartMaxFullPoints`. An oversized request reports its limit. Use full-population 2D density for millions of rows.
- Maps display up to 5,000 observations. Parallel coordinates and scatter matrices display up to 1,000 and can sample. Scatter/bubble support WebGL; maps and multi-coordinate matrices use Canvas.
- Violin and KDE approximate Gaussian density from 128 aggregate bins for up to 12 groups. Automatic bandwidth respects measurement units. For a constant group, specify a positive width where needed. Inspect bandwidth, original groups and exclusions. Box plots use type-7 quantiles up to 100,000 filtered source rows and t-digest above that. Outlier displays preserve both tails and distinguish displayed, omitted and total counts.
- Interval charts accept supplied center, lower and upper values. Within groups bounds can reflect the minimum supplied lower and maximum supplied upper value. These are not inferred confidence limits.
- Sankey links and sunburst nodes support native filter selections. A derived correlation coefficient has no exact source-row condition. Check the data table for grouped values, numerical status and omitted categories. [Diagnostic charts](diagnostics.md) · [Comparing estimates](chart-analysis-reassessment.md)

## Inspect a dense scatter plot

Choose **Chart renderer → Fast Canvas** independently of point sampling. Uniformly styled circular series with at least 10,000 valid points can be drawn in batches while retaining the points, coordinates and hover/click selection. Dense overlapping points can look different due to alpha blending. Variable bubble sizes, per-point styling, range selection and highlights use regular or progressively drawn Canvas as appropriate. The renderer indicator shows the active path. The preference is browser-local.

For a single scatter without group or size mapping, choose **Full 2D density** even when the point budget is exceeded. Cells count all valid pairs. Select a cell in the plot or cell list to add its X/Y bounds to current filters and load the original valid points in that region. Narrow again if a single cell exceeds the point limit. Return to full density to inspect another cell, or return to scatter to restore the original mode and sample size. Large plots render efficiently but export and rendering budgets still apply.

## Export and automation

In the preview choose **Export chart → Chart result rows (CSV)**, or use the export icon on a batch card. The file contains the rendered query result, such as aggregates or sampled points, under its original filters. This uses existing result rows. For all raw data choose **Export → Source data · All rows**. Chart image formats include PNG and SVG where supported.

The agent's `chart_catalog` and `GET /api/chart-catalog` describe the 47 chart contracts, including time and multiple-measure support. Proposals and execution share validation for fields such as `x_type`, `time_unit`, `time_zone`, `measures`, `dimensions`, `secondary_y`, `lower`, `upper`, `target`, `bandwidth` and `max_points`.
