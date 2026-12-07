# Choose an analysis from your question

**English** · [한국어](analysis-guide.ko.md)

Open the **Analysis guide** with a dataset selected. Start with what you need to learn, then identify the measurement type, unit of observation and study design. The guide suggests methods and explains their requirements. You can revise an earlier answer, use a guided sequence, or browse the [full catalog](analysis-methodology.md).

![Group comparison showing group counts and means](../images/en-guide/group-comparison-result.webp)

## Identify the question and observation unit

| Question | Start here |
| --- | --- |
| What values are present and missing? | Descriptive statistics, distributions or Data exploration |
| Do groups or conditions differ from each other or a baseline? | Define the contrast (mean, success proportion, rank distribution or another quantity) and the independent or paired design |
| Are two numeric variables associated? | Inspect a scatter plot, then consider Pearson for a linear relationship or a rank method for a monotone one |
| Can predictors explain or predict an outcome? | Decide between coefficient interpretation and prediction on new observations; identify whether the outcome is numeric, nominal, a count or censored time |
| Does a sequence change over time? | Establish the order and spacing, then choose decomposition, forecast or change detection |
| Are there clusters, patterns or unusual values? | Use unsupervised exploration and validate candidate patterns with external evidence |
| Does an observed distribution match a specified reference? | Define the reference before examining outcomes; use distribution diagnostics or a proportion, sign or goodness-of-fit test |

Ask what one row represents, whether individuals appear more than once, which rows are paired or clustered and whether time order matters. Decide which group or baseline is the reference, what difference would matter in practice and what result would answer the question. Statistics alone cannot reveal the sampling design. When these answers are unclear, inspect counts and distributions before choosing a test.

## Match the design to a candidate

| Observations and inference target | Methods to consider |
| --- | --- |
| One mean versus a specified value | One-sample t-test; inspect outliers, sample size and the mean interval. |
| Two independent groups, numeric outcome | Welch t for a mean difference without assuming equal variances. Mann–Whitney addresses ranks/distributions. A median-shift interpretation needs additional shape assumptions. |
| Three or more independent groups | ANOVA, Welch ANOVA or Kruskal–Wallis according to the target and assumptions. An omnibus result alone does not identify the differing pairs. |
| Two paired measurements per subject | Verify alignment, then use paired t for the mean of within-pair differences or Wilcoxon signed rank for a rank-based question. |
| Repeated measurements across more conditions | Consider Friedman for matched blocks. Retain subject pairing and use complete blocks. |
| One binary proportion | Exact binomial test with a defined success state and reference probability. The test and exact interval also handle all successes or failures. |
| One median against a reference | One-sample sign test. Ties with the reference are excluded. The sign-probability interval is distinct from a median interval. |
| A categorical distribution versus expected probabilities | Chi-square goodness of fit. Specify **all** categories, including unobserved ones, and their probabilities in advance. |
| Relationship between two categorical columns | Chi-square independence; consider Fisher exact for sparse independent 2×2 tables. For paired binary before/after states, consider McNemar. Multiple states or clustered samples need a suitable design-specific approach. |
| Several numeric outcomes against a reference vector | One-sample Hotelling T² for a single independent sample with adequate covariance rank. This is a different question from comparing multiple groups or paired vectors with MANOVA. |
| Predict a numeric value or class for a new unit | Use regression or classification. Evaluate on held-out data with a split reflecting groups and time. |
| Event counts under equal exposure | Poisson regression for nonnegative integer outcomes. Check dispersion and holdout diagnostics. The current model has no exposure-offset input. |
| Future observations on one sequence | Keep training earlier than evaluation, check gaps/duplicates and avoid mixing unrelated series. |

Normality tests can illuminate a distribution but do not pick the method automatically. The relevant assumptions may concern paired differences or residuals. Check effects and uncertainty as well as p-values. A nonsignificant test alone cannot establish equivalence, independence or normality.

## Work through a sequence

**Descriptive workflow** starts with a summary and optional distribution/normality checks. **Group comparison workflow** asks for independent two-group, independent three-plus or paired design before moving from summaries to comparisons. **Time series workflow** can inspect seasonality first or move directly to autoregressive forecasting. Seasonal decomposition needs meaningful periodicity and regular spacing. **Regression workflow** lets you investigate correlation and VIF, fit a model, then inspect residuals and predictive performance. Each step can be opened individually. Complete a run and inspect it before using the next step's recommendation.

For example, to explain sales with advertising and promotional spending, exclude transaction IDs and columns derived after the sale. Check dependencies across stores and dates. Use pairwise correlations and VIF because a linear combination of several predictors can cause collinearity even with moderate pairwise coefficients. Add an interaction only if your question is whether the slope varies with the other predictor. Mean-centering continuous predictors makes main effects interpretable at a typical value; it does not cure structural collinearity. Inspect residuals for curvature or changing spread. Use held-out data for prediction, keeping feature selection and tuning within training.

### Revise an answer or handle an unavailable method

Use the **Question and design** list to revisit an earlier choice. **Previous question** moves back one step and **Start over** clears the path. Returning from analysis in the same dataset keeps your answers; switching datasets opens a new path. If every suggested method is unavailable, choose **Describe the data**. For example, a four-row dataset falls below the 30-row implementation minimum of a classifier with that rule. Hover or focus the disabled card for the required/current count. Adding duplicate measurements of the same unit does not provide more independent observations.

## Configure, run and interpret

Open the recommended method and set target/group/order/event roles first, then measurements or predictors. Candidate controls explain incompatible types and reused roles. Change optional hyperparameters and processing scope if appropriate. Preflight checks valid rows, pairs, group counts, expected frequencies and parameter bounds. Resolve errors or inspect warnings. Passing these checks establishes computability only. Choose **Run analysis** when ready.

For a regional sales example, choose **Compare groups or a baseline → Numeric outcome → Independent units → Three or more groups → Welch one-way ANOVA**. Assign region as group and sales as measurement. Confirm that the displayed comparison asks about mean sales by region. The comparison question links back to its input controls.

Read distributions, group sizes, effect direction, units and confidence intervals. A p-value is neither the probability of the null nor effect size or business importance. For prediction, check split method and actual train/evaluation counts. Report the original question, design, data scope, method, estimate, uncertainty and limitations together. Send a saved comparison table, selected column, figure or summary to a dashboard when ready. [Run an analysis](analytics.md) · [Statistical inputs](statistics-input-guide.md)

The guide draws on [UCLA test selection](https://stats.oarc.ucla.edu/other/mult-pkg/whatstat/), [NIST assumptions](https://www.itl.nist.gov/div898/handbook/prc/section1/prc12.htm), the [ASA statement on p-values](https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf) and [Shmueli on explanation and prediction](https://doi.org/10.1214/10-STS330).
