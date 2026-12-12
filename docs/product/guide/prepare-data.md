# Choose a join, virtual pivot, or preparation workflow

**English** · [한국어](prepare-data.ko.md)

Start by deciding what the result should look like. Combining tables into one analysis dataset requires a different operation from passing a filter between charts.

| Goal | Operation | Example |
| --- | --- | --- |
| Stack rows with matching columns | **Concat** in preparation | Combine January and February transactions. |
| Add fields from rows with matching keys | **Join** in preparation | Attach customer tiers to orders to calculate sales by tier. |
| Turn measure names stored in rows into separate columns | **Virtual pivot** | Create one row per date with separate sales and cost columns. |
| Send a selection between charts that keep their own datasets | **Dataset relationships** | Filter orders by the region selected on a customer chart. |

## Save repeatable transformations in a workflow

1. Open **Data → Data preparation**. Add one source node per input dataset and select its dataset.
2. Add nodes for calculated columns, replacements, type conversion, or other transformations. Connect their ports, then open each node’s settings to choose input columns and rules. When an isolated Python executor is available, Python nodes can run pandas or Polars code.
3. For joins, check both keys and types. Repeated key values on both sides can multiply rows in the result. If needed, deduplicate or aggregate before joining.
4. Name the output node and review its preview. Branch the workflow and add an output node for each result you need.
5. Build the selected output or all outputs. Once the job finishes, open Data management to verify the source and row count of each derived dataset.

The source, its dimensions, and execution controls appear above the workflow. Select a node and preview it to inspect the sample input and output counts and the preview scope. Where available, the preview also shows excluded sample rows and changed cells; these sample counts are not full-dataset totals. To start from a column, open **Plan a change from a column** in the graph toolbar. From data exploration, **Prepare this column** opens that panel with the chosen column selected.

![A preparation workflow with a source, a calculated column, and a named output](../../images/en-guide/preparation.webp)

For example, calculate a tax-inclusive amount and save the result as **Adjusted orders**. Branch the same calculation into a row filter and save rows over a threshold as **High-value orders**.

## Chart measures stored as rows

Suppose your table contains date, measure name, value, and region. In a virtual pivot, choose date as the row key, measure name as the pivot field, and the numeric column as the value. Select the measures and an aggregation. If you need one region, filter by region before aggregation. The result exposes sales and cost as individual columns you can use in charts.

For linked filters, save the corresponding columns and filter direction in **Data → Dataset relationships**. To build a single analysis result across several tables, review the proposed paths, baseline row count, and key checks in connected analysis. [Preparation nodes and Python](../data-preparation.md) · [Relationships](../dataset-relationships.md) · [Connected analysis](../connected-analysis.md) · [User guide](../user-guide.md)
