# C07-D01 — regular-time diagnostics and decomposition

Source confirms normal Q–Q already exists in analysis, while builder lacks Q–Q/ACF/Gantt and analysis lacks seasonal decomposition. Prefer **ACF chart + classical additive seasonal decomposition**: together they address dependence and repeated temporal structure that autoregression/change points do not explain. Q–Q builder is useful workflow reuse but less new analytically; Gantt is a distinct future planning view.

ACF requires one ordered numeric series, unique regular numeric/time intervals and no silent compression across missing observations. Bound lag count and contiguous input scope; show lag-zero convention, constant-series failure and selected-window N. Any bands must disclose white-noise approximation, not generic confidence in a causal relationship.

Decomposition requires one series, explicit period, at least three cycles, regular order and no random sampling. Centered moving averages use future observations, so this is retrospective explanation, never validated forecasting. Preserve trend/residual edge nulls, phase alignment, seasonal zero-mean convention and reconstruction checks. No automatic period search, model persistence or simulation. Aggregate phase/diagnostic summaries may reach AI; raw time observations and residual rows remain excluded.
