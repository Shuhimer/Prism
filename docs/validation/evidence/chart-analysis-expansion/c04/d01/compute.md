# C04-D01 — 실행·정확성·데이터 규모

Source confirms 37 chart kinds lack OHLC/candlestick and 45 methods lack Gaussian mixture; schema/estimators have KMeans controls but no mixture covariance controls. Prefer **OHLC + GMM** to add temporal aggregation and probabilistic clustering after three categorical cycles.

OHLC needs typed time X and explicit open/high/low/close numeric roles. Existing y/secondary_y/lower/upper can represent open/close/low/high with clear metadata. Require finite complete rows and low≤min(open,close)≤max(open,close)≤high; do not manufacture missing prices. Full-source temporal aggregation uses first open/last close, min low/max high. Duplicate raw timestamps require an explicit tie policy; arbitrary engine row order is unacceptable. Bound output candles and expose bucket timezone/interval selections. Random candle sampling is invalid.

GMM must stay outside the categorical aggregate registry. It requires bounded complete-row loading, seed, component count, covariance type and regularization. Recommend diag default, 2–10 features, ≤10,000 fitted rows, uniform complete-row sampling in auto above budget; full covariance needs a separate cost gate. Return convergence, component weights, means, sample-relative AIC/BIC and bounded responsibility visualization. Defer persisted model/scenario support unless its end-to-end contract is implemented.

Alternative: missingness heatmap is cheaper, while seasonal decomposition adds time semantics with less model complexity. Validate GMM against sklearn on the identical selected standardized cohort, including singular/constant features and tiny clusters; test OHLC timestamp ties, extrema, DST and complete-row exclusions.
