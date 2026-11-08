# C03-D01 — next source-confirmed purpose

Current ChartKind/catalog contain ECDF and dumbbell but no mosaic; analytics catalog contains Pearson chi-square and exact McNemar but no Fisher, GMM or seasonal decomposition. Recommend **mosaic + Fisher exact 2x2** now, honoring the C02 concession that sparse independent-table inference should follow promptly. Probabilistic clustering and regular-time decomposition remain important distinct gaps for subsequent evidence-based selection.

Mosaic should show full-population contingency proportions with area proportional to observed count, explicit row/column orientation, N and exclusions. Empty cells need accessible zero-count information despite zero area. Bound category products before rendering; clicks select both native categorical keys.

Fisher requires two independent binary categorical roles and complete-pair counts, without implying matched subjects. Reuse typed level discovery for explicit orientation. Report exact two-sided p and a consistently defined conditional odds ratio with exact confidence interval using SciPy's contingency API. Do not combine its conditional estimate with a sample-OR interval. Zero cells and infinite bounds require explicit status fields, never silent conversion to a misleading zero or unexplained null.
