# Refreshable datasets and reusable results

English · [한국어](reusable-results.ko.md)

## Refresh a prepared output

A preparation run produces an immutable snapshot pinned to its inputs. To create a separate refreshable dataset, select the result under Data management and open **Automatically rebuild preparation** beneath its name.

1. Set the interval for checking inputs. The minimum and default are both 60 seconds.
2. Confirm repeated execution of the stored recipe and select **Create renewable dataset**.
3. Use the new dataset as a chart or dashboard source. Inspect build status and the last success on the builds screen.

Prism checks periodically. Unchanged inputs require no new physical dataset. Multi-source workflows pin all inputs for each run. Retry if a source is building. A failure or incompatible schema leaves the last successful version available. The original snapshot stays intact. Upstream SQL builds must publish before their changes reach dependent preparation runs.

Refreshable outputs are labeled **Derived**. Lineage shows accessible datasets. Success feedback remains visible when settings are collapsed. Manual refresh and schedule changes require ownership or an active workspace administrator role and current access to all inputs. SQL source delegation grants no preparation management rights. The UI follows server flags `can_refresh` and `can_edit_schedule`. Python code retains its normal isolation, permission checks and container resource limits.

## Reuse aggregate metrics

In the chart builder choose **Metric calculation** when saving an aggregation.

| Calculation | Result | Inputs |
| --- | --- | --- |
| Single aggregate | Sum, mean, count, median, minimum or maximum | Column and aggregate |
| Distinct count | Count of distinct nonmissing values | Column, including text |
| Ratio of aggregates | Numerator aggregate divided by denominator aggregate | Column and sum or count on each side |

Enter the metric name and columns. For ratios configure numerator first, then denominator, and check the displayed formula. Additional settings include description, unit, unique row key and default filters. If a joined source requires a unique row key, additional settings open automatically. Distinct count needs no second aggregation setting.

The form explains invalid configurations, such as summing text or missing a denominator. **Save metric** creates a definition. **Use this version** updates the chart. A ratio uses the two aggregates and returns missing when the denominator is zero. Metric definitions accept structured calculations rather than arbitrary SQL. Saved versions pin the dataset version, filters and definition. Select another version explicitly. Some chart mappings, including multiple measures, cannot use a reusable metric.

Open **ⓘ** in a dashboard metric chart to see definition version, unit, definition save time and pinned dataset version. Escape, Close or clicking outside returns you to the info button. The save timestamp uses your display zone and language. Check source freshness separately. Saved analysis widgets show input and sample evidence for the relevant run.

## Read large integers and small numbers

Row queries and dataset previews transmit integers outside JavaScript's safe range as exact decimal strings, preserving the final digits when copying or filtering identifiers. Server-side types and calculations remain unchanged. Numeric chart coordinates still use display precision. Nonzero absolute values below 0.001 use scientific notation, for example `0.0000004`. Zero, missing values and text identifiers remain distinct.

## Resume agent proposals

Each proposal keeps its own application state. Applying one of two leaves the task ready so you can return through history. A dashboard is marked applied after save confirmation. **Open in chart builder** changes the working screen. Save separately if you need a persistent asset.

<a id="보고서-스케줄-담당자-변경"></a>

## Transfer a report schedule

In report settings, administrators can open **Transfer report schedule ownership**, search for a schedule, select an active user and review recipients. The new owner needs dashboard edit access. Wait for any delivery in progress to finish.

Transfer defaults to paused. Enable **Resume future scheduled deliveries after transfer** to keep sending. Historical delivery ownership stays intact and old messages are not resent. Changing the schedule, owner or search resets confirmation and resume choices. Review the revised target and confirm again. On narrow screens selection fields stack vertically.
