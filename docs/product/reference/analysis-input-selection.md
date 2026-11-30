# Select analysis inputs and recommended columns

English · [한국어](analysis-input-selection.ko.md)

[Running analyses](../analytics.md) · [Methodology](../analysis-methodology.md) · [Processing scope](../analysis-scope.md)

Decide what one row represents. Repeated observations of the same subject require a different design from a single observation per independent subject.

| Analysis | Inputs |
| --- | --- |
| Descriptive statistics | Select any number of text, date or numeric columns. The default result order follows the source dataset. |
| Distribution diagnostics and independent-column tests | Up to 30 numeric measures, evaluated separately with their own valid rows. Group comparisons require a separate group column; names and numeric codes are supported. |
| Paired t, Wilcoxon and Kendall | Exactly two columns. Paired tests require measurements of the same subject in the same row. |
| Regression and classification | Select the target separately from numeric predictors, e.g. renewal as target and usage/visits as predictors. Encode categorical predictors in preparation. |
| Clustering, reduction and anomaly detection | Choose numeric features. For K-means check that enough complete observations remain for the requested cluster count. |
| Association rules | One transaction per row and 2–30 numeric 0/1 item indicators. Minimum support and method-specific budgets apply. |
| Survival | Positive duration, event (1) and censoring (0). Kaplan–Meier uses no predictors. Cox takes numeric predictors. At least five valid rows and two events. |

Once you specify a success state in an exact binomial test or an expected distribution in goodness of fit, auto-selection preserves the category column associated with that hypothesis. Redefine the hypothesis if you change the column.

## Ordered observations

Autoregression, CUSUM and Pettitt use one measure; ruptures uses 1–10. For duplicate timestamps, add order keys, e.g. capture sequence after observation time. Up to 16 ascending keys are supported. The full combination must be unique and complete. The first key must be numeric or temporal.

A single autoregression key must be regular. With composite order, forecasts advance by observation position. ARIMA, SARIMA, Holt–Winters, ETS, GARCH and Prophet require one series on one regular key. Prophet requires temporal order. Filter or aggregate to a single device/customer series first. [Change points](../change-points.md)

## How recommendations work

- Reuse full-schema statistics saved per dataset version at registration or update. Legacy versions receive a profile on demand. Distinct counts are exact through 100,000 rows and approximate above. Median is an estimate over finite values. Standard deviation uses the sample definition.
- Check type, input count, valid rows and variation. Numeric ranking awards up to 80 points for valid fraction, 15 for normalized unit-independent dispersion and 5 for distinct-value diversity. Categorical ranking uses 95 for valid fraction and 5 for diversity. Outside descriptive statistics, an identifier-like name together with a high distinct ratio incurs a 50-point penalty.
- Exclude target, group, order and event roles from feature lists. Some methods check joint validity with required roles. For Hotelling, mixed effects, ICA and Poisson, additional checks use up to 2,000 valid sample rows and 60 candidates for joint missingness and dependence.
- Scores describe usability and variation. Confirm substantive relevance, collection design, temporal leakage and repeated-subject leakage yourself.

## Method-specific requirements

| Method | Check |
| --- | --- |
| Basic supervised classification | At least 30 complete rows, 2–20 classes and at least four observations per class |
| Distribution fitting | At least ten valid numbers per column; Gamma and Weibull require positive values. Inspect KS distance because fit and assessment use the same data. |
| GAM | Numeric target and up to ten numeric predictors with additive nonlinear contributions |
| LP and MILP | Each row is a constraint, feature columns are variable coefficients and the target is its right-hand side. Set objective coefficients, direction and bounds; specify integer variables for MILP. Up to 5,000 constraints, without dropping or sampling them. |

[Statistical input design](../statistics-input-guide.md) · [Model parameters](../model-parameters.md)
