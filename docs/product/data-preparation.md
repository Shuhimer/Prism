# Prepare data with a workflow

**English** · [한국어](data-preparation.ko.md)

Open **Data → Data preparation**. Build a graph of source, transform and output nodes. A workflow can join multiple sources, branch at an intermediate node and produce several named datasets. In **Data exploration → Distribution**, **Prepare this column** opens a transform prefilled with the column you were inspecting.

![Preparation workflow and node settings](../images/en-guide/preparation.webp)

## Build and edit the graph

Start with an actual issue: inspect a sample, trim a category with stray spaces or review extreme numeric values. Select a node, then click a tool to extend its path, or drag a tool onto the graph. Edit it in the settings dialog. **Preview this change** highlights changed values, new columns and type changes on the result. On wide screens the controls and result sit side by side. On narrow screens the result follows the settings. Apply a change to keep it in the graph.

The palette groups row/missing-value operations, calculations/types, text/names and sources/combinations. **Grouped icons** is the default. Drag the divider to resize it and change how many icons fit. **Icons only** gives a single scrollable rail with tooltips. **Detailed view** shows names and descriptions and has its own width. On narrow screens the tools leave room for the graph. Use the actions beside preview and run to edit or delete the selected node.

Connect ports or use the searchable input selectors. Join and Concat each take a left and right input. Cycles, missing inputs and duplicate IDs are rejected. Name any intermediate or terminal output you want to publish. The workflow supports up to 40 nodes. **Generate selected outputs** or **Create all output datasets** submits independent persistent jobs. Each output publishes after all of its ancestors succeed. One failed branch does not undo another completed output.

## Join and concatenate sources

A join accepts up to 20 ordered key pairs and left, inner, right, full, semi and anti joins. Choose key cardinality intentionally. Default m:1 rejects duplicate keys on the right. Select m:m explicitly when row multiplication is intended. Null keys do not match; colliding right-side column names receive a `_right` suffix. Inspect source schema, composite key order, matched/missing values and output counts. Concatenation aligns names, preserving left column order in matching-schema mode or filling absent fields with nulls in union mode. Compatible types can be widened. Duplicates remain. Chain nodes for three or more inputs.

## Transform values and rows

| Goal | Operation |
| --- | --- |
| Create a measure | **Calculated column** accepts two columns and an operator or a formula such as `col("sales") - col("cost")`. Division by zero produces null. |
| Filter or sort | Compare a column and value, or combine expressions with parentheses and `&` / `|`. Sorting preserves input order for ties and places nulls last. |
| Deduplicate | Keep the first row by selected key columns, even if unselected columns differ. |
| Normalize text | Replace literal substrings, trim whitespace or change case. |
| Change schema | Rename/drop, infer a type or convert explicitly to string, integer, float, boolean, date or datetime. Duplicate names and dropping the last column are rejected. |
| Drop missing rows | Choose the basis column. Nulls, empty/whitespace strings or nonfinite numbers in that column exclude a row. Chain operations for additional required columns. |
| Impute | Use a type-compatible constant, mean or median. Numeric statistics exclude nonfinite values. Constant replacement recognizes whitespace-only strings. With no finite values a numeric median remains missing. |
| Handle outliers | Select detection and treatment separately. Convert flagged values to null, remove their rows, clamp to bounds or replace them with the valid population median. Existing missing values remain unchanged. |

GUI formulas support arithmetic, comparisons, parentheses and boolean combinations. They compile an allowed syntax tree to Polars expressions. For arbitrary Python use the separately configured [isolated executor](preparation-python.md).

**IQR** flags values strictly beyond Q1 − k×IQR or Q3 + k×IQR (default k=1.5). Fewer than four finite observations or zero IQR produces no flags. **Z-score** uses population standard deviation about the mean (default 3). **MAD** uses 1.4826 × median absolute deviation about the median (default 3.5). Both need at least two values and nonzero spread. **Percentile tails** defaults to 1% in each tail. Values on boundaries remain. Review the business meaning before removing valid extremes. Removing time-series rows can disrupt the observation grid.

## Convert dates and infer types

Compact `20261015135204` becomes `2026-10-15T13:52:04` as datetime. Date retains just the calendar day. Eight- and fourteen-digit dates/timestamps are recognized. For other string formats specify e.g. `%d/%m/%Y` or `%Y-%m-%d %H:%M:%S`. Invalid values fail conversion, while existing missing values remain missing. Check DATE/TIMESTAMP in Column information.

New CSV, JSON/NDJSON and Excel imports inspect all string values while streaming. Type inference ignores null, blank/whitespace and null markers. Leading empty rows need not determine the type. Use a correction workflow to revise a legacy dataset or override inference.

Inferred conversion requires every meaningful value to parse as the same supported type. Strings such as `00123` retain their leading zeros, and meaningful whitespace remains intact. Explicit DB schemas and old snapshots are preserved. Use a type-inference node to produce a new versioned output from a string column. DOUBLE, FLOAT and DECIMAL are recognized from their declared types.

## Preview, validate and publish

**Preview selected node** runs its upstream graph, starting with the first 1,000 rows per source. A Python preview output also has a 1,000-row cap. Joins or concatenations may expand intermediate results. The virtual preview displays up to 100 rows and 50 columns, prioritizing changed/new columns. Search for specific columns to preview. Preview counts, medians, quantiles and outlier thresholds describe the sample. Full data can produce a different result or expose invalid values.

Publishing pins input versions. If a version changed before submission, reload and preview again after HTTP 409. Once submitted, the job continues on the server if you leave. Source access is checked again for derived outputs and stored results. **Analyze this dataset** or **Create chart** opens a completed output in context.

The quality summary compares existing input and output version statistics (row changes, added/dropped columns, type/missing-count changes) rather than rescanning each intermediate node. Multiple inputs are compared separately. Preview metadata uses `quality.scope=preview_sample` and `full_data_validated=false`; completed results use `full_output` and `cached_version_statistics`. Counts are descriptive and cannot assert semantic correctness or per-row equivalence.

## Reopen or refresh an existing recipe

In **Data management**, select the derived dataset and choose **Edit preprocessing workflow**. The graph reopens on the original inputs and selects the corresponding branch. Edit, preview and create the output to publish a new dataset. Existing charts keep their original data. You can also reuse settings on the source or download recipe JSON. To publish a separately refreshable result from saved recipes, see [Reusable results](reusable-results.md).

## Ask the agent

With a configured model, **AI preprocessing recommendations** uses the current DAG, screen and column statistics to propose GUI operations, pandas/Polars code or a same-database SQL improvement. The panel supports docking, floating, separate window and close. `dataset_metadata` and `propose_preparation` provide source evidence and a proposed workflow. **Apply preprocessing settings** changes the draft only. Inspect the graph, generated SQL/code and preview, then explicitly submit the build. Stale proposals cannot overwrite a changed graph, selected node or source version.

The agent can inspect source types, permitted tables and the registered source identifier with `preparation_sql_sources`. It can propose same-database filter, projection, aggregation or join pushdown for review/download. Connection URLs, DSNs, passwords and environment-variable names stay out of the proposal. The proposal does not execute SQL or change a refresh schedule. Measure any improvement with the actual database plan. File uploads and legacy imports without provenance cannot establish common database identity. Administrators can use the same connector `resource_id` for aliases of one database.
