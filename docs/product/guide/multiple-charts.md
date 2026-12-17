# Create several charts from multiple Y columns

**English** · [한국어](multiple-charts.ko.md)

Use one shared X axis and a separate chart for each Y column when measures such as sales and profit were recorded on the same dates.

## Build the collection

1. In **Visualization → Chart builder**, choose a dataset and a supported chart type, such as a line, area, bar, scatter, bubble, or 2D density chart.
2. Under **Chart settings → Data mapping**, enable multiple charts. Choose the shared X column. For dates, check the time unit and time zone.
3. Search for and select the Y columns. With the [sample sales CSV](../examples/sales-demo-en.csv), choose `Date` for X and `Sales` and `Profit` for Y. Select **Month** and **Sum** to compare the two monthly totals.
4. Above the preview, set **Charts per row** to automatic or a number from one to four. Each widget can have its own size once it is placed on a dashboard.

The chart type bar offers bar, line, and scatter shortcuts. Open **All types** or search to find other chart types; the gallery shows why a type is unavailable when its inputs are incompatible. Automatic layout displays the number of columns currently in use. Choose **Collapse settings to compare** to make more room, then **Show chart settings** to restore them. A manual column preference is retained even if the available width temporarily limits the number displayed.

![Separate sales and profit charts using one shared date axis](../../images/en-guide/multiple-charts.webp)

Charts load as you approach them while scrolling. When you return to a small chart made from an uploaded file, Prism can reuse its recent result. Large charts and charts from connected data may be queried again. Up to four unfiltered sampled scatter plots with a shared numeric X axis can be requested together. Missing values and samples are handled independently for each Y column. Time axes and full-point mode use individual requests. Selecting points continues to filter other widgets after the chart is placed on a dashboard.

For several lines on the same plot, use **Multiple measures** in single-chart mode when the measures have compatible units.

### Why two charts may show different point counts

Consider two scatter plots from the same 240-row dataset. With a sample limit of 12, the sales chart displays 12 sampled points if more are valid. If the discount column has only eight valid points, all eight appear.

## Edit and send charts

- Use the pencil on a card to edit that chart. Check whether you are editing one card or the collection before changing a shared setting.
- Choose a destination dashboard that you can edit. Use **+** on an individual card or send the whole collection. The destination can contain up to 100 widgets, including existing ones.
- Follow the placement action to the dashboard and place the highlighted unplaced widgets. You can adjust each widget’s position, size, and filters on the canvas.

You can switch between the builder and analysis on the same dataset without losing a draft. If you switch datasets, leave these screens, or apply an AI replacement with unsent changes, Prism asks whether to keep editing, discard the changes, or send the current charts to the selected dashboard. Sending from this prompt continues only after the save succeeds. Reloading or closing the tab uses the browser’s leave-page prompt.

[Chart inputs and display limits](../charts.md) · [Dashboard layout](../dashboards.md) · [User guide](../user-guide.md)
