# Analyze connected workspace datasets

**English** · [한국어](connected-analysis.ko.md)

Combine attributes along saved relationships to build an analysis dataset at a known grain. For example, join customer region and product category to orders to compare sales by region, product and time. A relationship identifies matching keys and says nothing about causality.

Open **Data → Dataset relationships**. **Relationship model** edits key mappings and filter direction. **Workspace connections** finds candidates beyond the canvas. **Connected analysis** materializes a saved path.

## Discover links

Workspace connections shows connected and unconnected accessible datasets and suggestions. Results are paged. Search up to 100 of the highest-scoring candidates from the full workspace. Registration or refresh changes the inventory. Results may be reused for 30 seconds per data version, model revision and access scope. Choose **Check connections again** to recalculate immediately. No separate AI server or graph database is required.

The local recommender compares types, key names, exact distinct counts and qualified names, e.g. `customers.id` against `orders.customer_id`. Unrelated generic IDs, same-name continuous measures and disjoint numeric ranges are poor candidates. A score ranks candidates and does not measure the probability of a match. Selecting a suggestion opens the mapping editor and adds required nodes. Inspect, apply and save it explicitly.

## Check actual keys

**Check key matches** examines matching rows, missing keys and duplicates on either side, including composite keys. Null keys never match. The default examines the first 10,000 rows per source. When both sources fit, this is a full check. Otherwise, a low overlap in the leading rows may reflect source ordering. Only a full check with valid keys can apply the observed 1:1, 1:N, N:1 or N:M type. Verify business meaning independently.

For example, 1,200 orders linked to 120 unique customers can legitimately have 1,080 repeated customer-key rows on the order side.

## Build an analysis dataset

1. Save the relationship model, then open **Connected analysis**.
2. Select the base dataset representing one observation (e.g. an order).
3. Add up to five target datasets. Intermediate nodes are included automatically. Inspect the whole path.
4. From the base, use only many-to-one or one-to-one edges. If the path fans out, use the detail side as base or aggregate the many side first.
5. Name and create the dataset. The worker validates key uniqueness across the data, writes one Parquet output and opens Chart Builder on completion.

Left joins preserve base rows and leave unmatched attributes null. Duplicate column names receive prefixes such as `d1__`. Check row count and totals. A plan supports up to eight links including intermediates, and a preparation workflow up to 40 nodes. On very wide schemas, split the workflow if renaming would exceed the node budget. Exact metadata can block known duplicate keys in advance. Other cases need full execution checks.

For cross-filtering charts and tables, the relationship model alone is sufficient. Materialize the connected dataset when one analysis, model or chart needs columns from several sources. The agent can discover connections, inspect key evidence, plan saved paths and submit builds. Review new business relationships and choose the observation unit before generating a report. Output retains the source versions used at creation. Regenerate to include updates. [Relationship model](dataset-relationships.md) · [Preparation workflows](data-preparation.md) · [Analysis](analytics.md)
