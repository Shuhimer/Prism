# C06-D01 — 실행·정확성·데이터 규모

Source confirms current anova uses pooled within-group variance, whereas ttest uses Welch unequal-variance for exactly2 groups (sql_analysis.py210–220). No multi-group Welch method or rank-over-time bump chart exists in current literals/catalog.

Prefer **bump + Welch ANOVA**. Bump needs typed period X, category group and numeric measure; full server aggregation ranks categories within each period. Define rank ties and missing categories explicitly, retain period/series caps and never invent absent values as zero. Selection can use actual period bucket AND category, not a rank predicate. Display truncation must not recompute ranks within only visible series.

Welch ANOVA can aggregate per-group n/mean/sample variance in the engine, collecting at most20 summaries per independently analyzed feature. Whole-source execution is feasible without loading raw cohorts. Require ≥2 valid observations and positive variance per included group, distinguish zero dispersion from missingness, and use Welch-Satterthwaite denominator degrees of freedom. Test K2 equivalence to squared Welch t.

Numerical concern: direct sum/variance and raw inverse-variance weights overflow/underflow across extreme scales. Use centered scaled group moments and bounded high-precision summary arithmetic; do not copy unstable avg/std SQL unquestioned. Same-cohort feature/group counts, native group labels, batch Holm and actual full-population receipt matter. Alternative bounded SciPy f_oneway(equal_var=False) provides a reference and fallback but sacrifices full-source inference above its cohort budget.
