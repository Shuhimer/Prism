# Categorical tests, group comparisons and mean confidence intervals

English · [한국어](group-tests.ko.md)

[User guide](../user-guide.md) · [Chart and analysis methods](../chart-analysis-expansion.md)

First identify whether observations are independent or matched repeated measurements. The same two columns can require different tests depending on their study design.

## Chi-square test of independence

Use two distinct categorical columns from independent observations. Text, Boolean and finite numeric codes are supported. Each variable needs 2–20 levels among valid pairs. Review Pearson χ², asymptotic p-value, degrees of freedom and uncorrected Cramér’s V. Under table results switch between observed counts, expected counts and Pearson residuals. Send the desired result to a dashboard.

The server aggregates all valid pairs and retains empty strings as categories. Missing and nonfinite code pairs are excluded. There is no automatic Yates correction or conversion to Fisher's test. Expect a sparsity warning if any expected count is below one or more than 20% of cells have expected counts below five. Significance alone does not establish independence of observations or a causal relationship.

## Fisher's exact test of independence

Use independent observations in a 2×2 table, especially when sparse expected counts make an approximation unreliable. Select two distinct categorical columns with two valid levels each. Choose confidence level (95% default; common options include 90% and 99%). Report the two-sided exact p-value, conditional odds ratio and exact interval for that effect definition, checking row and column order for direction. The two-sided p-value and equal-tail interval need not be exact inverses.

Default mode retains all valid counts. A computational budget based on margins and a five-second process timeout bound the conditional effect and interval calculation. The UI reports budget limits in advance and preserves counts and p-values already computed. A p-value below numerical precision does not imply zero probability.

Explicit sampling selects up to 8,000 valid rows uniformly and computes **all** statistics on that sample. If a rare level disappears, counts remain visible and inference is marked unavailable. Infinity denotes an unbounded estimate/endpoint; an uncomputed value carries a separate reason. Saved and shared dashboards preserve these statuses.

## McNemar paired binary change

Choose before and after columns from the **same subjects**, with matching binary coding. Set the positive state from the two observed states across valid pairs; numeric codes are supported and either time point may contain only one state. Inspect the two-sided exact p-value, after-minus-before change in positive proportion (−0.4 means −40 percentage points), discordant pairs and transition counts.

Counts cover all valid pairs without sampling. Missing and nonfinite pairs are excluded. With no discordant pairs, p=1; equality is not established. Verify subject matching and independence across subjects from the data collection design. Saving to a dashboard preserves the run.

## Welch one-way ANOVA

Use one group column and 1–30 numeric measures to compare independent means allowing unequal variances. Each measure is analyzed independently for 2–20 groups. Group counts, means and sample variances over all filtered rows yield the approximate F statistic, numerator and denominator degrees of freedom and p-value. The comparison table includes raw and Holm-adjusted p-values across measures.

A group with fewer than two valid observations or zero variance leaves a descriptive summary and an explanation of unavailable inference. Decide whether a group exclusion is appropriate and apply an explicit filter if justified. Review within-group distributions and independence.

## Two-sample Kolmogorov–Smirnov

Compare distributions for two independent groups, using 1–30 numeric columns, a group column and an alternative. Review ties and the continuous-distribution assumption. Choose automatic, exact or asymptotic p-value calculation. The alternatives **less/greater refer to CDFs**; F(first) < F(second) corresponds to larger values in the first group.

Inspect D, p, maximum difference location and sign, requested/actual method and fallback reason. Multiple columns share a table with raw and Holm-adjusted values. Check the requested testing family, including failed columns. Auto and explicit sampling use up to 10,000 valid rows across both groups and keep consistent selected rows within groups. Compare source and selected N. Full (strict) checks the budget in advance. Identical values or one observation per group can still yield a statistic, but very small samples provide little power.

ECDF display may be thinned while D and p use the entire **selected cohort**. Distinguish display thinning, row sampling and binned approximations. Exact probabilities below numerical precision and zero at an asymptotic boundary have different interpretations. Invalid probabilities remain unavailable.

## Bootstrap mean confidence interval

Use independent observations. Time series, repeated subjects and grouped dependence require a design-specific resampling scheme. Select 1–30 numeric columns, each with at least two valid observations. Each column uses its own cohort.

Choose Percentile or Basic and a confidence level. Basic can go outside the observed range and is not clipped. BCa is unavailable here. Use 199–100,000 replicates (default 9,999). The bootstrap seed controls resampling with replacement. Source-cohort uniform sampling uses a separate seed of 42.

Compare means, lower/upper endpoints, observations, replicates and numerical statuses. Intervals are pointwise per mean; the table does not report p-values or Holm adjustments. The product of repetitions × observations × requested columns must be at most 100 million, and each column uses up to 10,000 observations. Auto samples within that budget; Full (strict) blocks excess. Changing replicates or column count can change cohort size. All point estimates and intervals within a result refer to the same cohort.

A zero-width empirical interval for a constant sample does not prove zero population uncertainty. Inspect warnings for small samples and undersupported tails. Send mean/interval summaries or tables to a dashboard.

[Chi-square](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chi2_contingency.html) · [Fisher](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.fisher_exact.html) · [McNemar](https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.mcnemar.html) · [Welch ANOVA](https://www.statsmodels.org/stable/generated/statsmodels.stats.oneway.anova_oneway.html) · [Two-sample KS](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html) · [Bootstrap](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html)
