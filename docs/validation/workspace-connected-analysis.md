# Workspace connected analysis validation

## Scope and findings

The review followed registration/statistics → relationship inference → preparation → charts/analyses → dashboard/agent integration. Existing dashboard semijoin filters did not supply joined columns to statistical/mining methods. Recommendations considered only explicitly selected canvas datasets and had no value-overlap evidence. The new relationship intelligence modules connect these flows through existing preparation workers and versioned datasets.

Changes include all-workspace metadata discovery, qualified key aliases, exclusion of bare IDs/continuous measures/disjoint numeric ranges, aggregate key evidence with explicit full/prefix scope, saved-path planning, source-grain preservation, exact-key preflight and full execution-time duplicate rejection. Graph direction for filtering remains independent of join planning. AI planning/execution uses compact versioned arguments to avoid sending wide rename workflows through the model context.

## Reproducible checks

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 POLARS_MAX_THREADS=2 PYTHONPATH=backend \
  .venv/bin/python -m pytest backend/tests/relationships backend/tests/data/test_preparation.py \
  backend/tests/ai/test_connected_analysis.py backend/tests/ai/test_agent.py \
  backend/tests/ai/test_agent_workflow.py backend/tests/ai/test_agent_reference_lifecycle.py \
  backend/tests/ai/test_compaction_references.py -q
cd frontend
npm test
npm run build
```

The Python test path for preparation can be located with `rg --files backend/tests | rg '/test_preparation.py$'` in older checkouts.

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 POLARS_MAX_THREADS=2 \
  .venv/bin/python tools/connected_analysis_browser.py --output /tmp/prism-connected-review/browser
node scripts/check-locales.mjs
.venv/bin/python tools/check_docs.py
```

The browser runner uses disposable local application storage and Chromium. Its data fixture contains 1,200 orders, 120 customers, 12 products, four regions and 80 unrelated support records. No external model or production data is required.

## Recorded results

- Focused backend suites, including existing agent/reference lifecycle checks: **179 passed, 6 skipped**. The six skips are opt-in isolated Python container tests requiring `PRISM_RUN_PYTHON_CONTAINER_TESTS=1` and `prism-python-preparation:dev`; this feature uses GUI preparation, not Python execution.
- Frontend suite: **82 passed**; production build successful (existing bundle-size advisory).
- Real browser workflow: passed, no unexpected API errors or page exceptions, no 390px horizontal overflow. The intentionally invalid fanout plan returned the expected 422 and disabled creation.
- Actual output: **1,200 rows × 12 columns**; region/amount chart returned the unchanged **64,530** total. A separate regression exercises the descriptive analysis HTTP endpoint on the prepared result.
- Documentation: **159 Markdown documents**, no missing local links. **12 catalogs × 4,422 messages** passed placeholder/source checks. Guide assets are included in the installation ZIP; raw test captures are excluded.

The evidence inspector is tested using its clipped bounds and a viewport screenshot. Full-page browser capture was observed to reset its nested scroll position, so it is not used as evidence that key counts are visible. The product scrolls completed inspection results into the inspector, and the visible output includes 120 distinct customer keys and 1,080 repeated order-key rows.

## Assertions

- Discovery includes datasets absent from the canvas, paginates the inventory and reuses version-aware metadata. New catalog entries or graph revisions invalidate the cache; unavailable dataset names/IDs do not escape through the response.
- Inference recognizes `customers.id` ↔ `orders.customer_id` with matching types. Approximate uniqueness is not promoted to exact evidence. Generic `id` matches and continuous measures are excluded.
- Composite-key inspection reports duplicate, missing and matching counts without raw rows. Prefix evidence does not claim whole-data coverage/cardinality.
- Orders → customers → regions and the product branch are compiled once per source. All output columns have unambiguous names, including collisions with pre-existing `d1__` names. Invalid revision, missing paths and row-multiplying paths fail before execution.
- Exact metadata duplicates fail during planning. With approximate metadata, a duplicate after the inspected prefix still fails during full preparation execution; no output dataset or Parquet file remains.
- Actual preparation output retains the base row count and supports table, chart and descriptive analysis APIs. The normal result dataset reuses existing dashboard/statistical/mining contracts.
- A scripted AI provider exercises discovery → evidence → plan → connected preparation, real job identity, task continuation and version references. Read-only/draft-only calls cannot advertise execution; stale version arguments do not submit a job. A 300-column plan fits below the agent tool output budget.
- Browser UI reviews a recommendation, inspects key evidence, saves the mapping, chooses two connected datasets with an automatic intermediate source, creates the analysis data and opens it in the chart builder. Desktop light/dark and mobile layouts are inspected.

## Limits and artifact policy

Scripted provider checks establish tool contracts, not an external model's analytical quality. Small fixtures do not establish 100-million-row throughput, distributed load capacity or population-level accuracy from a sample. Existing analysis snapshots are not automatically refitted by dashboard filters. Temporal/as-of relationships, arbitrary semantic synonyms, causal inference and automatic fact-table aggregation are outside this implementation.

Only selected user-guide screenshots and reusable regression code are kept in Git. Raw browser output, local datasets, logs and pytest artifacts were removed after review. Product and architecture documentation describe the shipped behavior and limits.
