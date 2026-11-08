# C02-D01 — ML/mining priority

Source check: ChartKind/catalog now include ECDF but no dumbbell; analysis catalog has chi-square and numeric paired tests, but neither McNemar nor Fisher. Recommend **dumbbell + exact McNemar**. Fisher improves sparse independent tables; McNemar first fills the distinct paired-binary design that Pearson explicitly excludes.

Dumbbell: categorical x, two explicitly named numeric measures; aggregate complete pairs within each category, expose paired count/exclusions, endpoint values and signed difference. Full SQL aggregation, bounded categories, endpoint colors plus shapes. Do not imply causality or individual change from group summaries. Test asymmetric missingness, negative endpoints, equal values and reversed measure order.

McNemar: two columns representing the same two state labels, one matched subject per row; accept numeric codes, require identical state semantics. Full paired counts, no sampling/latest/tuning/model persistence. Return 2x2 transitions, discordant b/c, exact two-sided `scipy.stats.binomtest(b,b+c,.5)`, discordant balance and exclusions. Zero discordance: p=1 with explicit no-discordance note. Test asymmetric transitions, label/order symmetry, null pairs and incompatible labels. Repeated rows remain an independence/design concern; never silently deduplicate subjects.
