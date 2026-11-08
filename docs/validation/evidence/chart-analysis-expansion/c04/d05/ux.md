# C04-D05 · Final vote and frontend commitment

Read all four actual D04 responses. Yes to OHLC/candlestick + gaussian_mixture, with hyperparameters.mixture_components 1–8 and the existing KMeans k≥2 rule unchanged. Accept the measured 100M joint proxy and four covariance families; it is a conservative fitting budget, not a latency guarantee. Starts default one and GMM regularization remain separate from unrelated model settings.

OHLC: five explicit roles, reusable numeric columns, full-population uniqueness/projected-collision/envelope checks, and latest valid-candle display default 5,000/max20,000. Preserve actual elapsed time, flat candles, noncolor direction and separate invalid/older-omitted/window receipts. Shared virtual data replaces native large tables; no repeated dashboard footer.

GMM: valid one-feature/one-component models, explicit covariance/regularization/components plus starts/iterations/seed disclosure, settings-specific scope before run, honest complete-row sampling and same-cohort likelihood/AIC/BIC. Warn about constant features, nonconvergence and model-membership interpretation. Exclude stale target/group/order/persistence/tuning from requests; no hidden control should block a valid model. First-coordinate projections distinguish displayed from fitted observations.

I own frontend implementation/unit/SSR tests after trigger and provide an immutable private bundle/manifest to coordinator for actual browser evidence. I will review its screenshots. Gates include method switching, k=1, covariance budget changes, OHLC old-window collisions, extreme finite ranges, and saved/public metadata parity.
