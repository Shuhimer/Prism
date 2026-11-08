# C07-D04 — actual peer review and dimensional safeguards

Read all four D03 files. Accept one-feature `seasonal_decompose`, shared native ordered loader, auto/full/latest cohort semantics, and no fitting during preflight. Global invalid order cannot be repaired by sorting away nulls; selected-window missing measurements reject rather than compress time. Calendar grid detection must identify cadence without pretending it inferred the seasonal period.

Dimensional gate from visual: additive seasonal/residual components use measurement units; multiplicative seasonal/residual components are dimensionless while trend retains measurement units. Public receipts must retain those units, centered-filter parity/edge support and phase origin, without returning hidden phase/model arrays beyond the selected artifact.

The proposed period cap10,000 requires an actual O(N) moving-average implementation or measured cost gate; direct N×period convolution at N100k is not automatically cheap. Phase-profile/AI output also needs a declared bound and omitted-phase receipt. Raw component rows never enter generic aggregate summaries.

ACF test full selected values against a direct biased-autocovariance reference; validate lag0, lag clamp and variance-zero failure separately from valid constant decomposition. Check ±1e308/shared-offset stabilization, native large-order spacing, month/calendar versus elapsed DST, even/odd seasonal filters, two-cycle warning and exact reconstruction only where trend/residual support exists. No numerical null may become a fake zero.
