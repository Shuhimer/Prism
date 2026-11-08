# C03-D04 — actual peer review and confidence-level challenge

Read all four D03 contracts. Accept compute's fixed lazy registry, inference's `fisher_exact` identifier/status fields, visual's zero-cell geometry and UX's visible odds direction. Numeric validation must remain unchanged outside the registry.

Support root/UX's separate confidence_level choices 0.90/0.95/0.99, default 0.95. This replaces my D03 fixed-only assumption; never reuse alpha. The conditional estimate, count table and Fisher p must remain unchanged across confidence choices, while intervals nest monotonically. Check the same SciPy conditional object at each level. Interval widening is a deterministic verification, not evidence that empirical coverage has been certified.

Scientific boundary: with positive margins, zero cells produce zero or infinite conditional estimates; report these exact states, not generic undefined. An infinite upper endpoint must stay visibly unbounded after public sanitization and assistant summarization.

Agent summary allowlists should include Fisher Metrics/Observed counts and chosen confidence/orientation, preserving two-table/40-row limits and truncation receipts. Registry import must use registered modules only; an unknown method must never become an import path. Snapshot restoration retains the chosen confidence even if current controls or mosaic filters change.
