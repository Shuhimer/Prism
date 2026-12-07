# Model dataset relationships

**English** · [한국어](dataset-relationships.ko.md)

In **Data → Dataset relationships**, map columns and choose how selections travel across datasets on a dashboard. Each workspace has one saved model. The datasets remain separate. To create a joined dataset, use [Connected analysis](connected-analysis.md).

## Create a relationship

1. Register at least two datasets and add them to the canvas.
2. Drag from a connector or use **Add relationship**, especially on a narrow screen. Search the source and target columns.
3. Match keys with the same business meaning and data type. Names may differ. Convert incompatible types in preparation first. Add up to eight ordered component pairs to form a composite key. Arrays and structs are unsupported.
4. Choose filter direction (source to target, target to source or both) and declare cardinality (1:N, N:1, 1:1 or N:M). Cardinality describes the intended relationship and does not enforce uniqueness.
5. Apply the mapping, then save the model. Node positions are saved too. Click a line or relation in the list to edit it. Apply or cancel pending edits before saving. Removing a node from the model removes its incident links when saved and leaves the source data intact.

Search and scroll through virtualized columns. Validation identifies duplicate or missing keys, incompatible types and overlong paths.

## Review suggestions

**Workspace connections** includes accessible datasets outside the canvas. **Recommend relationships** considers only the current 2–30 canvas datasets. It scores candidates by column names, types and distinct-count metadata without sending source rows to an AI service. Browse/search up to 100 top results, ten per page. Empty datasets and already indirectly connected pairs are excluded. Removing a node also removes its suggestions.

Open a candidate to inspect the mapping. A score does not verify actual key overlap or composite uniqueness. Use **Check matching keys**, confirm the business key and direction, then apply and save. You can map differently named columns manually. The agent can read models, suggest relationships and plan analysis over saved paths with the same permission and validation checks.

## Follow dashboard selections

For customer → orders ← product, selecting a customer region restricts orders to matching customer keys. With a permitted path onward, product views can show the matching products. Click, brush or select a table cell. Conditions from one source apply together to the same row, and conditions across sources combine with AND. Server-side semijoins avoid multiplying target rows when keys repeat. Null keys never match.

A widget needs a valid directed path and enabled interactions. Clearing selections removes filters. Saved statistical/mining results and AI explanations remain snapshots. Report and shared views also support propagation, subject to the visible chart/table columns allowed by the share. Intermediate relationships and internal dataset IDs stay private.

## Limits and recovery

The model supports 100 datasets, 100 relationships and paths of up to 12 edges. A filter request supports 20 source datasets and 100 conditions per source. Cycles and ambiguous multiple paths are rejected. Repair stale mappings after deleting a source or changing a key type. Another tab picks up saved changes on refresh or periodic checks.

Storage uses workspace SQLite locally and PostgreSQL in a cluster, with migration `dataset-relationships-v1`. Existing Polars streaming, DuckDB spill and worker paths handle queries. Check the planned execution path for large key sets. The schema endpoint `/api/datasets/{id}/schema` loads names, counts and metadata without sample rows. Retry an unavailable node independently.

Moving between views in the same workspace session retains draft mappings. Reloading, closing or switching user/workspace can discard them. Confirm before discarding modified mappings. Saving locks editing until the request completes. A conflict or failed save retains the draft. **Reload → Discard changes** loads the current server revision. **Continue editing** keeps your draft.
