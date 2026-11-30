# Filtering, sorting and header distributions

English · [한국어](exploration-reporting.ko.md)

[Data exploration](data-exploration.md) · [Dashboard editing and reports](dashboards.md)

Click the magnifying glass in a column header to enter a filter, or right-click a cell to start with its value. Open **Distribution** in Data exploration for a larger view.

## Read the active conditions

The chips above an exploration or result table show the column, operator and value. Click a chip to remove that condition. Click the sort chip to remove sorting, or reset to clear both filters and sorting. Up to three filters are visible. Open **+N** for the rest. Small dashboard tables provide these controls in their filter and sort dialog.

## Filter and sort by type

Right-click any cell to sort ascending, sort descending or clear the column's sort. Text cells offer equality, exclusion, contains and does not contain. Numeric and date cells also offer comparisons against the selected value. A missing cell offers inclusion or exclusion of missing rows.

The header magnifier opens the filter dialog for that column. Text supports contains, starts with, ends with, equals and their applicable negative operators. Numbers, dates and timestamps support equality, inequality and open or inclusive bounds. The editor uses number, date/time or Boolean inputs as appropriate. All types allow a missing-value condition. Source tables use column metadata. In-memory result tables use native value types.

Click a **header name or arrow** to sort immediately. Click again to reverse, then again to remove. Sort by up to **five columns** in priority order. A new column is appended. Header badges such as `1↑` and `2↓` show priority and direction. Use **Filter and sort → Sort priority** to reverse, reorder or remove keys. Remove a key before adding a sixth. Missing values sort last in either direction. Server tables apply filters and sorting before returning visible rows.

<a id="헤더-요약으로-분포-빠르게-보기"></a>

## Use header summaries

**Header summary** is off by default. Turn it on beside **Filter and sort** to see histograms with numeric X-axis values, or value frequencies for text, dates, timestamps and Booleans. Hover for bin bounds and counts. The tooltip, accessibility description and expanded distribution identify the scope and number of rows. Filtering refreshes summaries. Sorting alone can reuse them.

Click a numeric bar, or drag across bars, to filter a range. The selection snaps to bin edges. Only the last bin includes its upper endpoint. Use arrow keys to move, Shift to extend, and Enter to apply. A new selection replaces the previous header selection on that column. Manual filters and other columns stay active. Use × to clear the header selection.

Text columns show the **ten most frequent values**. Open **More (…)** to search and scroll through frequencies fifty at a time. Include or exclude up to fifty selected values. Selections persist across searches and pages. You can also click or drag over visible category bars.

Server-side filters apply to the **entire source** even when a summary uses a sample. Counts and percentages in the popup use the summary scope. Up to 100,000 filtered rows, server summaries use all rows. Above that, the default is a random sample of 10,000. Summaries load progressively for visible columns and a small buffer, on a queue separate from row requests. In-memory tables summarize filtered result rows. On small dashboard tables, right-click the header and select **Show header summary**. Scrolling, header sorting and filtering remain available.

## Choose the data scope

Exploration defaults to **All rows** up to and including 100,000 rows and **Random sample, 10,000 rows** above that. Change the scope and click **Apply** to refresh the miniature and detailed charts together. While you edit the sample size the previous result stays visible.

| Scope | Rows used |
| --- | --- |
| All rows | Aggregate the full dataset on the server. Large datasets take longer. |
| Random sample | Sample N rows without replacement. For a saved version, the same rows are used across columns and repeat requests. |
| First N | First N in source order. |
| Last N | Last N in source order. These may have any timestamp. |

Enter an integer from 1 to 1,000,000. An oversized request uses all rows and displays **All rows**. The denominator for percentages includes every retrieved row, including missing and invalid values. Other valid categories are grouped under Other. Check the actual row count when interpreting a sample.

Full, random, last-row and virtual queries use background jobs and the cluster queue where available. Retry a failed request from the detail view. The cache distinguishes versions and scopes. Files retain physical row order. Joins and rebuilt virtual datasets can change order. When a large join or pivot uses the SQL executor, partial queries align samples across columns by logical order over all columns. Sorting can be expensive even for a small requested sample.
