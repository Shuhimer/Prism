# C01-D03 — scientific and execution contract challenges

I accept ECDF plus Pearson categorical independence, without automatic Fisher or Yates. Adversarial cases:

1. **Severely imbalanced groups:** 999,999 observations in A and one in B. Each ECDF must end at one with its own valid denominator; never divide by combined N. Include group identity in selection. Compare exact and histogram results against independent counts; 13 observed groups must fail before truncation.
2. **Near-unique identifiers:** two numeric ID columns with mostly unique values. Numeric-coded categories remain supported, but enforce level and cell-product caps before materializing a contingency matrix. Warn when a role is nearly unique; do not silently bin numeric categories, merge rare levels or infer an association from deterministic identifiers.
3. **Sparse margins:** construct a 2x2 table with one rare category and an observed zero. Return observed zeros, expected counts, minimum expected, count/fraction below five and any below one. State unreliable asymptotic calibration. Drop unused levels so expected-zero cells never enter the test. Raw Cramér’s V remains an association magnitude, not causal evidence.
4. **Finite floating groups and measures:** distinguish typed categories `1`, `1.5`, string `"1"` and missing. Exclude infinite measurements and state counts. Histogram edges must remain finite for values near opposite float limits and constant groups; exact ties must coalesce. Every valid row belongs to exactly one bin.
5. **Repeated subjects:** duplicate each subject’s record ten times. V remains unchanged while Pearson p-values become artificially smaller. Return an independent-observation assumption note; no automatic deduplication without a subject model.

ECDF contract: mode `exact`/`histogram_approximation`, valid/excluded counts per group, common edges, bin counts, cumulative counts, denominators and interval closure; exact maximum and last histogram edge finish at one. Click cumulative predicates and brush interval predicates must differ explicitly.

Execution proof: instrument queries and row materialization on a source above 100,000 rows; aggregate output is bounded, histograms use O(N) assignment, and no raw N-row dataframe is fetched. Chi-square rejects sample/latest; auto/exact retain full counts. Persist source/filter provenance, execution mode and observed contingency totals. Mutating source data or dashboard filters after saving must leave the snapshot unchanged; a fresh run must reflect the changes.
