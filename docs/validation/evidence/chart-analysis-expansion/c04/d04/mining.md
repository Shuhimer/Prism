# C04-D04 — actual peer contract challenges

Read all four D03 files. Resolve the naming conflict before coding: prefer inference's `gaussian_mixture` and separate `mixture_components`; this preserves KMeans k≥2 without weakening a shared field. Accept compute's joint proxy provisionally, pending its measured covariance benchmark. Auto/exact must expose the identical settings-specific row budget; preflight must never fit.

Agree with inference's covariance inverse transform. Spherical standardized covariance becomes feature-specific diagonal variances in original units; a single original-unit variance would be false. Check finite scaler/model outputs on extreme inputs and fail explicitly if arithmetic overflows. Constant features are not automatically illegal for a one-component regularized model, but provide no clustering separation; warn instead of claiming discovered groups.

Public/assistant privacy gate: a safe component-summary receipt may include fitted weights, means, covariance and convergence, but observation-level responsibilities/assignments remain excluded even if a table happens to have a friendly title. Preserve exact fitted cohort/seed, AIC/BIC scale and nonconvergence through snapshots.

Accept visual's reusable numeric OHLC roles for flat candles; reject projected-time collisions rather than choosing an arbitrary row. Distinguish malformed-envelope exclusions from missing/nonfinite values. Full-source validation must precede the latest display window so invalid older data cannot hide behind truncation.
