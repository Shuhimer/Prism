# C06-D01 — ranked trajectories and heteroscedastic means

Source confirms existing `anova` uses classical equal-variance ANOVA, while `ttest` already uses Welch; there is no Welch multi-group method or bump chart. Recommend **bump + Welch ANOVA**, keeping regular-time decomposition/ACF as unfilled subsequent purposes.

Bump: typed time, categorical entity and numeric measure. Aggregate the full cohort per time/entity, then rank observed entities per period. Specify competition ties (1,1,3), descending/ascending direction and missing-period gaps; never silently impute zeros or break statistical ties alphabetically. Rank axis is reversed visually. Bound entity/time output transparently, with native time-plus-entity predicates; rank itself is not a raw measurement filter.

Welch ANOVA: 1–30 independent numeric features and a categorical group, using full group counts/means/sample variances rather than sampled raw arrays. For each feature return F, numerator/denominator degrees of freedom, p and per-group summaries with Holm across features. Require positive estimable within-group variances or report an explicit unavailable component; never divide by zero and invent significance. Validate the sufficient-statistic formula against SciPy's unequal-variance ANOVA and the two-group identity F=t_Welch². Preserve native coded group identity and no raw-observation assistant tables.
