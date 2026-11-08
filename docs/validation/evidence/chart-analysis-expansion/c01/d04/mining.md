# C01-D04 — cross-feature blocking checks

Accept Pearson uncorrected analysis and projected-DOUBLE ECDF. Warn on Decimal/HUGEINT/unsafe-integer projection; do not claim original-value equality.

Selector roles must propagate through builder, shared-chart validation, saved configurations, assistant tool schemas/text validation, candidate discovery, preflight and dashboard serialization. ECDF uses measured **y** and optional categorical group; chi-square uses exactly two categorical features, including numeric codes. Do not reuse target/group requirements or numeric-variance gates. Execution metadata must identify full aggregation, valid/excluded pairs, categories, filter/source provenance and saved-run scope; approximation metadata belongs to chart output, not analysis sampling.

Three blocking integration tests:

1. **Shared ECDF permissions:** share allows x/group but denies measured y. Direct render, saved-chart render and assistant creation reject; allowing y succeeds. Include forbidden group rejection. Check projected threshold selections and raw measurement brush preserve the authorized column.
2. **Agent method acceptance:** assistant text and structured tool both accept chi-square and numeric-coded categorical pairs. The same input must reach full contingency aggregation rather than numeric descriptive analysis. Missing/third/duplicate feature, sample/latest mode and forbidden columns reject consistently. Verify returned method, source counts and uncorrected policy.
3. **Saved dashboard preservation:** save chi-square, attach run to dashboard, then change filter/source data. Saved tables, metrics, heatmap and provenance stay unchanged; a fresh run changes. Save grouped ECDF, reload its chart configuration, and confirm measured y, group, approximation mode and cumulative selection behavior survive.

Fixtures: asymmetric nonordinal codes `{1,7,42}` versus `{0,9}`, rare levels, observed-zero cells, paired/null-only rows, tied measurements and unequal groups. Assert independently calculated counts, exclusions and per-group denominators.
