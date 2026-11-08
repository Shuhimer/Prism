# C04-D02 — actual four-opponent review

After all five D01 files existed, read compute, inference, UX and visual. Retain unanimous OHLC + GMM; acknowledge UX's broader missingness alternative, but this pair introduces temporal ranges and probabilistic membership rather than another categorical purpose.

Concede compute's tighter initial GMM feature limit of ten. Diagonal covariance is a sound default; expose spherical as another bounded option, and admit full covariance only after an explicit feature/component cost benchmark. AIC/BIC compare the same selected standardized cohort, never different samples. Unsupervised fitting does not need fabricated holdout accuracy. Report sampling seed separately from estimator seed if existing selection machinery fixes one independently.

Inference's scaler-persistence point matters: if model persistence is deferred, record scaling means/scales and component summaries in the saved result, without pretending it is a reusable predictor. Keep GMM outside categorical aggregate handlers and assistant row-table allowlists; component aggregates may be explicitly admitted later, responsibilities must remain observation-private.

Prefer the majority's supplied unique-time OHLC first. Defer compute's first/last bucketing until an explicit tie/order contract exists. A bounded latest candle window must disclose omitted rows and dates; random sampling cannot preserve the path.
