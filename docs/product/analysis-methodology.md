# Statistical methods and expert catalog

**English** · [한국어](analysis-methodology.ko.md)

Methods have one primary family and can also appear under related purposes. Within each family Prism puts foundational methods first. This order aids navigation and does not represent measured popularity. [Start from your question](analysis-guide.md) · [Input design](statistics-input-guide.md)

## Methods and input counts

| Family | Usual display order and feature count |
| --- | --- |
| Descriptive statistics and distributions | Descriptive statistics (all or selected columns), normal Q–Q, ECDF, maximum-likelihood distribution fit (normal/gamma/Weibull). The last three take 1–30 columns. |
| Associations and exploration | Pearson/Spearman correlation, Kendall tau-b, variance inflation factors. Correlation/VIF take 2–30, Kendall exactly two. |
| Statistical inference | Shapiro–Wilk, one-sample t, Welch independent t, paired t, ANOVA, Welch ANOVA, exact binomial, chi-square independence, chi-square goodness of fit, Fisher exact, Levene, one-sample sign, Mann–Whitney, Wilcoxon, Kruskal–Wallis, McNemar, Friedman, two-sample KS, bootstrap mean interval, Bartlett, D’Agostino–Pearson, Anderson–Darling, Bayesian normal mean interval, Hotelling T². |
| Regression | Linear, polynomial, Ridge, Lasso, Elastic Net, Poisson, decision tree, random forest, KNN, SVR, gradient boosting, XGBoost, LightGBM, CatBoost, Huber, quantile, PLS, Bayesian Ridge, additive splines (GAM), mixed effects, regression model comparison. Polynomial takes 1–8 predictors, GAM/mixed effects 1–10, Poisson 1–20 and others 1–30. |
| Classification | Logistic, decision tree, Gaussian naive Bayes, KNN, random forest, SVM, gradient boosting, XGBoost, LightGBM and CatBoost. Each takes 1–30 predictors plus a separate class target. |
| Clustering | K-means, agglomerative, DBSCAN, Gaussian mixture, MiniBatch K-means, HDBSCAN, BIRCH, spectral. Gaussian mixture takes 1–10 features, hierarchical/HDBSCAN 1–20 and others 1–30. |
| Time series | Seasonal decomposition, Holt–Winters, ETS, autoregression, ARIMA, SARIMA, Prophet, GARCH conditional volatility. One measurement plus ordering. |
| Anomaly and change detection | IQR, robust Z, Isolation Forest, LOF, HBOS, one-class SVM, CUSUM, Pettitt, ruptures. CUSUM/Pettitt take one measurement, ruptures 1–10 and others 1–30. |
| Associations and patterns | Apriori, FP-Growth, Eclat. Each uses 2–30 item columns. |
| Dimensionality and features | PCA, truncated SVD, NMF, FastICA, kernel PCA, t-SNE, UMAP, mutual information. MI can screen all numeric candidates or a user-defined subset. SVD takes 2–30, t-SNE/UMAP 1–20 and the other transforms 1–30. |
| Optimization | LP and mixed-integer LP. Use 1–30 decision variables plus the constraint right-hand side. |
| Survival | Kaplan–Meier uses duration and event status. Cox proportional hazards also takes 1–30 predictors. |

For inference, binomial and goodness-of-fit require one feature. Paired t, Wilcoxon, chi-square independence, Fisher and McNemar require two. Friedman takes 3–30, Hotelling 2–30 and the remaining tests 1–30. Where multiple columns are tested separately, decide what family of hypotheses to report before interpreting the results. Required group, target and order roles are separate from feature counts.

## Availability and recommendations

Model cards and column selectors use stored type, coverage, distinct-count and variation metadata to explain known incompatibilities. Counts for individual columns cannot establish joint completeness, group sizes or matched observations. Preflight validates the actual roles, sample policy, parameter bounds and usable data; check the reason beside disabled choices. Set a source-informed limit or choose all eligible columns for feature screening. For Poisson regression the candidate combination is screened for complete separation of zero counts and checked again against the training data.

## Methodology facets

EDA includes descriptive statistics, Q–Q, ECDF, normality, correlation, Kendall and PCA. Time-series discovery also includes CUSUM, Pettitt and ruptures. Anomaly detection spans outlier and change-point families. Cox belongs to survival and can also be found through regression. LP/MILP optimize a supplied objective subject to constraints. The agent helps use the application, but does not add a statistical estimator. Causal experiments, deep learning and AutoML have no runnable catalog entries. A normality check appearing under EDA does not make it a prerequisite for comparing means.

The ordering and facets come from `backend/app/features/analytics/methodology.py` and are shared by the service and agent catalogs. After editing them, run `python scripts/update_analysis_catalog.py` and `python scripts/update_analysis_catalog.py --check`. [Navigation](navigation.md) · [Executing analyses](analytics.md)

## Method references

For a binary proportion, declare the success state and alternative before computing the exact interval. For a one-sample sign test, observations tied with the reference are excluded and the sign-probability interval is distinct from a median interval. For goodness of fit, specify all categories and expected probabilities in advance. A sparse-table Monte Carlo calculation can generate multinomial counts under the null and records its seed, repetitions, tolerance and Monte Carlo uncertainty. Poisson regression uses a log link for nonnegative counts and currently assumes comparable exposure without an offset input.

[UCLA test selection](https://stats.oarc.ucla.edu/other/mult-pkg/whatstat/) · [SciPy binomial test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html) · [statsmodels sign test](https://www.statsmodels.org/stable/generated/statsmodels.stats.descriptivestats.sign_test.html) · [SciPy chi-square](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chisquare.html) · [Monte Carlo testing](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.monte_carlo_test.html) · [UCLA Poisson regression](https://stats.oarc.ucla.edu/r/dae/poisson-regression/) · [statsmodels GLM](https://www.statsmodels.org/stable/generated/statsmodels.genmod.generalized_linear_model.GLM.html)
