# C05-D02 · Actual opponent exchange

Read all four D01 files; accept Bland–Altman + KS and the distinction between paired agreement and independent distribution comparison. Agree that full agreement moments must not depend on displayed-point thinning. Keep first/second labels and signed B−A visible, with native two-column point selection. Derived mean/difference brushing stays disabled. Constant differences remain valid; arithmetic overflow and dropped pairs need explicit reasons rather than fabricated zero coordinates.

For the first Bland–Altman version, clearly name the classical 95% limits of agreement. Do not reuse Fisher's confidence_level: individual-difference coverage and uncertainty in a statistic are different parameters. If configurable coverage is later added, it needs a separate agreement setting and assumption text.

Accept compute's bounded within-group complete-row sampling proposal for KS, subject to actual cost measurement. UI must distinguish “Data scope” from “P-value calculation”: an exact p on selected samples is not a full-data analysis. Show both selected and population group sizes, calculation mode and ties warning. Avoid arbitrary minimum group sizes beyond the statistical contract. A CDF plot can be thinned for display without changing D/p; do not compute the test from rendered steps. No persistence, tuning or scenario controls belong here.
