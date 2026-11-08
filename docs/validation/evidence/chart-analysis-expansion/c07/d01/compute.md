# C07-D01 — 실행·정확성·데이터 규모

Source confirms QQ exists only as a bounded analysis method (exploratory.py), not a live builder kind. Seasonal decomposition/STL is absent, and statsmodels is neither declared in pyproject/runtime lock nor importable in the current environment.

Prefer **normal QQ builder + classical seasonal decomposition**, with ACF a strong chart alternative. QQ can use full-source bounded quantile summaries and normal theoretical positions; exact versus approximate quantiles and tail resolution must be explicit. Derived theoretical coordinates are not original-value brush predicates. Whole-source summaries and plotted-quantile count must remain distinct.

For decomposition, avoid claiming STL while implementing a different algorithm. Classical centered moving-average trend plus phase means can use NumPy/SciPy already installed, with additive/multiplicative modes, explicit seasonal period and at least2 cycles. Require ordered unique regular observations; no hidden interpolation, aggregation, random sample or missing-row deletion. A chronological bounded latest window may support huge sources with truthful earlier-row exclusions. Calendar-month regularity must be distinguished from equal elapsed milliseconds.

If STL is preferred, add/test a pinned statsmodels dependency and lockfile compatibility against current NumPy/SciPy/Pandas; import availability is not evidence of API compatibility. Either implementation remains descriptive decomposition, not forecasting, seasonality significance or validated causality. Validate reconstruction, endpoints, positivity for multiplicative mode, constant/short/irregular data and full/window provenance.
