# Statistical and predictive inputs and results

English · [한국어](statistics-input-guide.ko.md)

[Analysis guide](analysis-guide.md) · [User guide](user-guide.md) · [Model input review](https://github.com/Shuhimer/prism/blob/master/docs/validation/analysis-model-input-result-review.md) · [Statistical screen review](https://github.com/Shuhimer/prism/blob/master/docs/validation/audit36-statistics.md)

Methods with similar inputs or interpretations are grouped here even if they appear in different menu areas.

## First run

From Data management or Explore data select **Summarize this dataset**. Descriptive statistics initially selects every column, including categorical columns, in source order. Narrow the selection if needed, then run. Opening settings does not execute the analysis. Read the interpretation with the original table, valid count and exclusions.

## Interpret the values from a run

For each of the 102 methods, result interpretation relates **returned values** to the analysis. Confirm rows and scope before comparing effects, test statistics, p-values, intervals, predictive metrics, clusters or components. A missing statistic or failed column stays unavailable. Check that you are looking at the intended saved run.

- A small p-value does not measure practical effect size. A large p-value does not prove equality or normality. Distinguish raw from Holm-adjusted p-values, and pointwise from simultaneous intervals.
- Coefficients, variable importance and simulation describe associations or model sensitivity. Evaluate predictions using the reported training, holdout or cross-validation design, and preserve chronology for time series.
- Clusters, components, flagged outliers and rules depend on the cohort and settings. Check collection design, independence, representativeness and model assumptions separately.

In the example sales data, mean sales per transaction are about 109.82 million and the median is 106 million. Use the column-level table for other counts and ranges. [Read the worked example](guide/read-results.md)

![Descriptive statistics, interpretation and per-column summaries](../images/en-guide/analysis.webp)

## Compare columns and diagnostic plots

Normality tests and independent-column tests produce one comparison table. Each row identifies success or failure, rows used, reason for failure and available statistics. Select a row with a click, Enter or Space to inspect that column. Sorting and filtering preserve selection by column identity.

The normality Q–Q plot uses the observations tested. Display thinning to 5,000 points does not change the p-value or analysis N. Failed columns show their reason and clear the previous chart. **Send selected plot to dashboard** creates an unplaced widget. Open the board from the completion prompt and place the highlighted object. Dashboard filters do not refit stored analyses.

![An analysis result with its Q–Q plot](../images/en-guide/qq-result.webp)

<a id="기술통계분포"></a>

## Descriptive statistics and distributions

Descriptive summaries cover text, dates and numbers and may include completely empty columns for missingness. Default result order follows source columns even after select-all, recommendations or API submission. Header sorting overrides the default until reset. ECDF, Q–Q and normality analyze each measure independently, reporting valid/excluded rows. One failure preserves other results. Normality belongs to inference in the menu.

Normality accepts 3–10,000 valid observations. Shapiro–Wilk p-values above 5,000 observations have limited accuracy. Review Q–Q and effect magnitude, especially in large samples. ECDF displays exact steps up to 5,000 unique values in scope and identifies binned display approximations above that. Explicit sampling changes the actual analysis cohort.

## Paired tests

Paired t and Wilcoxon require two measurements from the same subject on the same row. Equal sample sizes alone do not establish pairing. If paired differences have zero variance, paired t preserves the effect and degenerate interval but leaves t/p unavailable. Wilcoxon can use constant nonzero differences; all-zero differences are rejected. Review symmetry of differences, independence across pairs, zero handling, continuity correction and the reported tail/approximation.

## One population: proportions, signs and categories

**Exact binomial.** Select a categorical column, typed success state, reference probability and two-sided, less or greater alternative. At least one valid trial and at most two observed states are required. Text, Boolean and finite numeric codes keep their identity (`1`, `"1"` and `true` differ). Constant all-success/all-failure columns are valid. Supply an unobserved success state of the same type when necessary. Review successes/trials, observed proportion, difference from reference, exact p-value and the pointwise Clopper–Pearson interval for the chosen alternative.

**One-sample sign test.** Compare counts above and below a reference median for up to 30 numeric columns independently. The UI accepts exact integer references within ±9,007,199,254,740,991. Ties count toward valid observations but not tested trials. At least one nontie is required. Examine the continuity assumption and impact of ties for discrete data. The interval estimates the probability of a positive sign among nonties, rather than the median itself. Compare raw and Holm-adjusted p-values in one table and open column details for ties, reference and pointwise intervals.

**Chi-square goodness of fit.** Compare one column against a prespecified distribution. Supply 2–20 possible categories, each with positive probability, summing to one. Keep possible unobserved categories and resolve any observed undeclared category. Degrees of freedom are categories minus one; no distribution parameters are fitted from these data. If an expected count is below one or more than 20% are below five, Auto simulates multinomial counts under the specified null using Monte Carlo. Otherwise it uses the asymptotic test. You can explicitly request Monte Carlo. Inspect repetitions, seed, p-value resolution and simulation standard error. If asymptotic-only is requested despite sparsity, p is unavailable but counts, statistic, Cohen's w and Pearson residuals remain. Residuals are descriptive.

All three use complete valid observations in Auto/Full (strict) with no random or recent-window option. Missing and nonfinite numeric codes are excluded; empty strings remain categories. Review sample design and power in addition to operational minima.

## Correlation and association

Each correlation coefficient uses pairwise valid observations. Inspect **Analysis result table → Pairwise observation counts**: in a 12-row dataset a pair with four joint observations has n=4. Pearson constants and pairs with fewer than three valid values have blank entries. Kendall tau-b needs variation in both paired columns.

Apriori treats a row as a transaction and numeric 0/1 columns as items. Missing transactions are excluded rather than interpreted as absent items. Record support, confidence, lift, parameters and sampling scope. Rules establish association only.

## Regression and classification

Select numeric predictors distinct from the target. Regression needs a numeric target, classification a class label. Encode categorical predictors in preparation. Missing/nonfinite rows are excluded. Confirm usable N before running. Compare regularization, trees/depth, kernel/C, quantile or PLS components as available. Tuning on supported paths uses training data with a separate evaluation holdout. Additional catalog methods use declared `algorithm_parameters` and do not automatically tune or retain full-row model assets. Supported supervised methods provide scenarios through stored JSON prediction state capped at 8 MB. Avoid random holdouts for repeated subjects or time-dependent observations.

### Poisson count regression

Select a nonnegative integer count target and 1–20 numeric predictors. At least 12 valid observations are required. Training N must exceed the number of coefficients including the intercept and contain a positive count. Counts must survive conversion exactly. A constant positive target can be valid, but exact predictor dependence and nonconvergence are checked separately.

The current model assumes equal exposure across observations and accepts no offset. Check observation period, event opportunity, independence and conditional mean/variance. Pearson dispersion is a diagnostic. Standardization uses training statistics only. Coefficients and intervals return to original predictor units. Exponentiated coefficients are conditional mean count ratios per one-unit predictor change with other inputs held fixed. Intervals are pointwise asymptotic Wald intervals. Overflowing ratios are unavailable. Separate holdout mean Poisson deviance, MAE and RMSE from training diagnostics. Simulations compare conditional mean counts.

## Time series and change points

Autoregression uses one measure and regularly spaced numeric or temporal order. Zoned timestamps retain their zone in forecast tables; charts use a UTC axis. Composite ascending order keys resolve duplicate times and forecast by observation position rather than elapsed time. Separate independent series by filtering or aggregation.

CUSUM, Pettitt and ruptures preserve order. Above method limits they use the latest contiguous range in order. Check the selected bounds and N. Configure ruptures cost, algorithm, jump, minimum segment, change count or penalty. The UI explains impossible combinations. A detected boundary identifies a candidate change in level or distribution. Investigate cause and individual anomalies separately.

## Method and column availability

The catalog identifies proven incompatibilities among 102 methods using cached metadata, role coverage, minimum N and server capabilities. Unavailable methods remain visible with reasons. Only the active method needs detailed column eligibility. Missing or approximate evidence remains undecided. Exact distinct/valid counts can establish a minimum violation; the UI shows the requirement and known count. This check does not scan every row.

Marginal statistics alone cannot establish joint completeness, group sizes after exclusions, balanced classes, pairing or valid ordering. Preflight on selected inputs checks those combinations and parameters. You must identify target, group, order and event roles based on your design. Check independence, power and assumptions separately. A stale dataset version on an agent request returns `409`; refresh the screen and retry.

## Automatic selection and input requirements

**Auto select** reuses complete versioned column profiles for type, valid count, cardinality, dispersion and missingness. Exclude selected target, group, order and event roles from predictors. Current parameters affect eligibility. For example, t-SNE perplexity and UMAP neighbors must be below N, KNN neighbors must fit training N after holdout, and polynomial terms/components and training windows must fit available data. NMF requires nonnegative values and Gamma/Weibull fits positive values. Open the recommendation evidence for minimum N, time window and exclusions.

On explicit auto-selection only, Hotelling, mixed effects, ICA and Poisson can check joint missingness and dependence on up to 2,000 valid sample rows and 60 leading candidates. These sample checks supplement cached profiles, not catalog availability. They cannot prove full rank across the final training split or predictive value.

Auto-selection preserves compatible configured hypotheses for exact binomial and goodness of fit. If an assigned column becomes unusable, it reports the reason. Choose a different column and redefine its success state or expected distribution yourself. McNemar preserves compatible before/after order, positive state and typed label coding. Actual pairing cannot be inferred from statistics. LP/MILP rows represent constraints: auto-selection avoids incomplete coefficient columns, retains declared objectives/integer variables and does not sample constraints or add unrelated variables. Users declare objective and integrality. Constant coefficients can be valid; size and scale limits still apply.

## Choose a method and follow up

The [analysis guide](analysis-guide.md) asks about purpose and study design to narrow candidates. Selecting a candidate opens its configuration. Choose inputs, review preflight and run explicitly. Choose **I am not sure** to explore or investigate assumptions without committing to a design. The expert path groups methods into twelve areas in editorial order. Shapiro–Wilk alone is not a gate for all other tests. Use Q–Q, ECDF, descriptive summaries and design evidence together. [Methodology](analysis-methodology.md)

### Screen a thousand candidate columns

- For linear associations choose a numeric target in regression and **Screen all dataset columns**. Compare absolute Pearson correlations and paired counts. Apply the top N or individual choices; the target method rechecks the combination.
- For class differences choose a classification target and evaluate all columns. Correlation ratio η measures separation of numeric predictor means across classes, treating text labels and numeric codes as categories.
- For nonlinear associations use **Dimensionality reduction and features → Mutual information feature scores** with a numeric target and **All numeric predictors**. Review each score and N and open a new linear regression from selected top-ranked variables.

With 1–30 explicitly selected mutual-information predictors the cohort is jointly complete across those inputs and target. With 31 or more or all numeric predictors each score uses its own predictor/target pairs. All-column paths check later columns and exclude the target. Pearson uses a shared row sample with pairwise finite values. Large sources can be sampled. High scores from small N need particular care. Scores consider each variable separately; they can miss interaction-only effects. For performance reporting split off evaluation data before screening to avoid leakage.

### Before interpreting coefficients

Check pairwise correlations, then use VIF for 2–30 numeric predictors on shared finite rows. VIF near one suggests little linear overlap. Infinity indicates numerical dependence and constant columns have undefined VIF. When N is close to predictor count apparent perfect dependence can reflect sample size. Review definitions and N before removing columns.

For OLS pairwise interactions, optional mean centering defaults off. Inspect the actual training means in run details. Simulations take inputs in original units.

## CSV data with missing values

After ranking candidates, auto-selection preflights the current model. If individually valid predictors have too few jointly complete rows, default selection can try a smaller combination. Explicit count or preservation requests are honored. Failed validation leaves existing choices intact and explains why. Set the target or group first when these roles define your question.

Independent column methods use that column's valid observations. Paired methods need both values in a row. Analysis missing-value handling can create a new dataset by dropping incomplete selected inputs or filling numeric values with means/medians. Imputation there uses the whole dataset before evaluation splits and is unsuitable for reporting predictive holdout performance. [Preparation](data-preparation.md) · [Analysis execution](analytics.md)

A multi-column Q–Q analysis computes native ranks and quartile reference lines using all valid observations within each selected scope. It shares a 5,000-point display budget across columns, keeping both tails. With 28 columns this is at most 178 points per plot. Running a single column allows up to 5,000 points. Display thinning is separate from an explicitly sampled analysis scope.
