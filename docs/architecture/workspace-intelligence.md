# Workspace relationship intelligence

The service already had three independent building blocks: persisted column statistics, a directed relationship forest for semijoin dashboard filters, and version-pinned multi-source preparation. Relationship intelligence connects those blocks without introducing another database, model provider, or worker implementation.

```mermaid
flowchart LR
  A[Authorized workspace inventory] --> B[Persisted column metadata]
  B --> C[Explainable relationship inference]
  C --> D[Bounded key evidence]
  D --> E[Reviewed relationship graph]
  E --> F[Dashboard semijoin filters]
  E --> G[Observation-grain analysis plan]
  G --> H[Existing preparation workers]
  H --> I[One versioned output dataset]
  I --> J[Charts / statistical models / mining / reports]
```

## Responsibility boundaries

`backend/app/features/relationships` owns:

- `recommendations.py`: a key-name/type index, narrow dataset-qualified aliases, exact metadata uniqueness and disjoint-range exclusion. Bare generic IDs and non-key continuous measures are excluded. Candidate scores rank heuristic evidence; they are not probabilities. All indexed matches are scored, with the best 100 retained.
- `discovery.py`: authorized workspace inventory, connected components, isolated datasets, stale-schema warnings and pagination. The in-process cache holds at most 16 snapshots for 30 seconds. Its key includes identity/workspace/catalog, visible dataset identities and versions, and saved graph revision. Inventory authorization runs even on a hit. Request-scoped metadata and SQLite connection reuse avoid repeated profile loading. Data registrations/updates invalidate the key; explicit refresh bypasses the cache.
- `evidence.py`: projected key-only queries limited to 10,000 rows per side by default (API 100–50,000). SQL returns aggregate counts, never raw key values. Scope is `full` only if both source populations fit; otherwise `first_rows`. Samples cannot establish population coverage, absence of overlap, uniqueness or causality. This bounded inspection uses the existing resource-limited engine session.
- `planning.py`: saved graph revision validation, undirected path selection, column provenance and collision-safe aliases, version-pinned preparation DAG compilation. Filter direction does not imply join direction. LEFT m:1 joins preserve the base observation grain. Declared 1:N/N:M paths and exact single-key metadata showing duplicates are rejected; the existing Polars preparation executor rechecks right-side uniqueness against the full input. Missing matches retain base rows with null attributes. Up to five selected additions/eight joins/40 preparation nodes are supported. Multiple selected branches share intermediate sources rather than rejoining them.

The HTTP routes are POST `/api/relationships/discovery`, `/evidence`, and `/analysis-plan`. Planning is read-only. UI execution submits the returned recipe to the existing `/api/datasets/{id}/prepare` route, reusing local jobs or the cluster queue, authorization, source-version validation, storage, lineage and retention policy. No new queue kind, cluster resource or migration is required. Execution materializes one final dataset; planning and discovery do not copy source rows.

The frontend retains the existing graph editor and adds connection discovery and connected analysis views. New data can be reviewed from outside the canvas; choosing a suggestion opens an editable draft. The planner explains unsafe row multiplication before enabling execution. Light/dark themes use existing color tokens.

## Agent integration and context limits

Typed tools are `discover_workspace_relationships`, `inspect_relationship`, `plan_connected_analysis`, and `run_connected_analysis`. Discovery paginates both the dataset index and the retained candidate list. The agent plan omits the recipe and includes only a 40-column mapping preview plus compact execution arguments. The server regenerates the plan and verifies every expected source version before submitting it; wide rename DAGs never need to round-trip through model arguments. Job receipts, structured dataset/version references, permission gates and automatic task continuation reuse the existing agent implementation.

The agent discovers available data rather than assuming all datasets belong in one join. Unrelated data may remain separate report sections. New business mappings remain reviewable drafts in the relationship UI. A validated plan is not proof of execution; only a successful preparation result supplies an output dataset ID. Actual analyses must still use the analysis catalog, feature recommendation and preflight contracts.

## Boundaries

This is an explainable metadata inference and relational analysis layer, not a learned causal model. It does not infer composite foreign keys, arbitrary semantic synonyms, temporal/as-of joins, or automatically aggregate incompatible fact grains. Large prefix inspections are deliberately labeled. Existing forest/path limits remain in force; user-created data lineage and semantic relationships are distinct structures. No claim of 100-million-row join throughput follows from small regression fixtures.

See [user workflow](../product/connected-analysis.md) and [base relationship execution](dataset-relationships.md).
