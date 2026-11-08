# C05-D01 — agreement versus distribution shape

Source catalogs contain paired mean/rank tests and analysis Q–Q, but no Bland–Altman chart, two-sample KS, ACF or seasonal decomposition. Recommend **Bland–Altman + two-sample KS**, while retaining regular-time decomposition as a distinct unfilled purpose rather than declaring it covered by autoregression.

Bland–Altman: two same-unit matched numeric measures, x=pair mean, y=ordered difference, full complete-pair bias and descriptive limits bias±1.96 sample SD. Limits are not confidence intervals or guaranteed individual bounds; independence/approximately normal differences require review. Bound plotted observations separately from full-population moments. Constant differences remain valid descriptive results. Explicitly handle extreme-value mean/difference arithmetic and browser coordinate range.

KS: one numeric measure and exactly two independent groups, complete valid values per group; return D, p, group sizes and maximum CDF-gap location/direction. Use bounded, documented SciPy exact/asymptotic policy; flag ties/discrete measurements because continuous-null p calibration no longer follows automatically. No model persistence, prediction scenario or tuning. Assistant output exposes aggregate ECDF-gap evidence, never raw sample values. Test location/scale alternatives, swapped-group symmetry, ties and sample-scope receipts.
