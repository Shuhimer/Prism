# Explore a dataset

**English** · [한국어](data-exploration.ko.md)

Choose **Data → Data exploration** and check the dataset name, row count and column count. Use **Data**, **Distribution**, **Column information** and **Descriptive statistics**. Arrow keys move between tabs, Home/End selects the first/last. Column information and descriptive statistics remember their own search. Clear search to restore the list.

The missing-cell summary shows the count of missing cells and affected columns. Open it to focus Column information on those columns, then clear the filter to see all columns. The help icon explains coverage and the nonmissing fraction. The table requests only visible rows and columns and a nearby buffer, reusing results until the query, data version or viewport changes.

## Inspect, sort and filter rows

Click a header to cycle through ascending, descending and unsorted and the magnifier to filter it. In filter settings, maintain ordered sort keys for up to five columns. Right-click a cell for actions based on its column type, such as including/excluding a text value or applying a numeric bound. Check active conditions, then clear individual rules or reset them. Raw data filters change the row query. Metadata-table filters operate on the metadata rows.

For tied sort values on very wide files, the source file order provides a stable tie-break when more than 1,024 keys would otherwise be needed.

**Header summary** defaults off. Visible headers load distributions on demand. Rounded boundary chips display ≈; hover to see the exact filter boundaries. Numeric histograms show value ranges and support click/drag filtering. Text headers show leading categories and a **More distribution** control for their distribution. Choosing a value in the header popup filters the table.

## Compare distributions

Browse columns in source order on the left. Select one to see a detailed distribution on the right. The list loads visible summaries on demand. Numeric columns use bins and text columns show category counts and shares. Use **More distribution** to search or page through other values. The exploration distribution popup only inspects the data. A separate header popup can apply filters.

Whitespace markers distinguish categories with leading/trailing spaces. To merge these values, choose **Prepare this column → Trim whitespace** and preview the change before creating a derived dataset. Shares use the selected row count as denominator, including missing and invalid values. Constant and all-missing columns have explicit states. Binary previews use hexadecimal strings. Convert to a suitable numeric/string representation for meaningful distributions; flatten nested data upstream when needed.

| Scope | Data used |
| --- | --- |
| Default | All rows through 100,000, otherwise a random sample of 10,000 |
| All rows | Full server-side aggregation |
| Random sample | N rows without replacement |
| First N / Last N | Original row order, without implying chronological order |

Use N from 1 to 1,000,000. Values above the dataset size use all rows. Press **Apply** to replace the displayed scope. A regenerated virtual dataset can have a different row order. Full aggregations and virtual data can take longer.

## Read statistics and correct types

**Column information** lists type, distinct count, missing count/rate and approximate flags. **Descriptive statistics** shows valid count, mean, median, sample standard deviation (ddof=1), minimum and maximum. Approximate medians are labeled. Tables reuse registration/refresh metadata. Only finite numeric values contribute to numeric statistics. Older missing statistics display a dash. For an all-text dataset, switch to Distribution to inspect frequencies.

Open **Manage source and column types**, select a managed source and choose **Create corrected dataset**, then use **Auto-correct types** for automatic inference or **Change column type** for per-column overrides. Preview uses the first 1,000 rows. Saving a derived dataset validates against all data and preserves the source and existing charts. [Preparation workflows](data-preparation.md)
