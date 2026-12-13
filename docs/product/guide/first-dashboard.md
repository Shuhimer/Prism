# Build your first interactive dashboard

**English** · [한국어](first-dashboard.ko.md)

Find the region with the highest sales, then click that region to see its monthly trend. The example contains 1,440 synthetic transactions from 2026. Sales and profit are in millions of Korean won (KRW). On GitHub, open the file and choose **Download raw file**. [Download the sample sales CSV](../examples/sales-demo-en.csv)

## 1. Register the sample

1. Choose a workspace on Home and open it.
2. Go to **Data → Data management**. Drop the CSV in the file area or choose **Upload data**.
3. Select the registered file and check the details. You should see **1,440 rows and six columns**.

![Data management with the source selected and its row and column counts in the details pane](../../images/en-guide/data-management.webp)

## 2. Compare sales by region

1. In **Reports → Dashboard builder**, open the dashboard actions menu (…) and create a dashboard. Go to **Visualization → Chart builder** and select the uploaded dataset.
2. Choose a **bar chart**. Under chart settings, choose `Region` for the category, `Sales` for the measure, and **Sum** for the aggregation. To rename the chart, edit its title in the basic settings.
3. With filters cleared, you should see four bars. The total for Honam is **42,330.6**, and the Capital region total is **36,741.6**. Select **Mean** to compare average transaction size, then restore **Sum** for this exercise.
4. Choose your new dashboard as the destination and send the chart to it.

![The chart builder displaying four regional sales totals with Region selected for the category axis](../../images/en-guide/chart-builder.webp)

## 3. Link the region selection to a monthly trend

1. In Chart builder, create a **line chart** from the same dataset. Choose `Date` for X, **Month** as the time unit, `Sales` for Y, and **Sum**. If the time unit option is missing, check the type of `Date` in Data exploration.
2. Send the chart to the same dashboard and open it for placement. In the unplaced list, choose the action to place both widgets automatically. Drag or resize either chart.
3. Turn on **Widget linking** with the chain icon in the dashboard toolbar, then click a region’s bar. The applied filters should show that region, and the line should show only its sales. Click the bar again or choose **Reset all** to see all regions again.
4. Open report view to hide the editing tools. To extend this report, add total sales, total profit, transaction count, a sales-by-channel chart, or a table of individual transactions.

If the line does not change, check that both charts use the same dataset and that the line widget has **Receive dashboard filters** enabled in its selected-widget settings.

![An English sales report with region, monthly trend, channel, and profit charts](../../images/en-guide/dashboard-report.webp)

[Chart types and time axes](../charts.md) · [Share and export dashboards](../dashboards.md) · [User guide](../user-guide.md)
