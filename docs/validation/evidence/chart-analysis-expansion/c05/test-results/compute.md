# C05 central integration — frozen

Implemented after all25 actual D01–D05 responses and C04 gates passed. No source changes preceded the explicit C05 trigger.

## Contracts

Bland–Altman is registered as bland_altman with distinct numeric A=x/B=y, no group/time semantics, full finite-pair moments and sample/full point display(default5000/hard20000). Catalog explicitly distinguishes classical1.96SD agreement limits from confidence intervals and disables derived brushing. Shared selection roles expose only original A/B ranges. Scientific agreement.py remains visual-owned.

Two-sample KS uses ks_2samp/ks_two_sample.py in the numeric service, outside the aggregate categorical registry. Dedicated h.ks_alternative and h.ks_p_method remain independent of execution_mode. INDEPENDENT supports1–30 features through existing ColumnBatch/Holm, each with its own complete measured+group cohort. Exactly2 groups/min1 each and constant D0 are valid; original methods' minimum-row/variation rules are unchanged. Full/exact/auto/sample loading is bounded at10000 total complete rows; source exact beyond the bound rejects before dataframe loading. Unsupported model storage/tuning/scenario rejects before the global saved-scenario shortcut.

Selection adds optional KS-only groups and measurement_dtype; baseline receipts are unchanged. Every KS child receives ordered source/eligible/selected group counts before ColumnBatch. The standalone Group observation counts table is updated too. Combined rows retain fixed safe p_status/requested_p_method/actual_p_method/group-count summary fields alongside numeric raw/Holm p. P-status is not lost when numeric p is0.

## Native group identity and projection

The actual Arrow UHUGEINT counterexample required native bounded cursor.fetchall, not Arrow or engine.rows(Decimal→float). The caller LIMIT is at most10001 rows and measured values are explicitly projected to finite Float64; native group Python integers/Decimals remain object values. Known Float32 groups are restored to their declared dtype. Source group queries fetch at most3 native levels, using lossless VARCHAR only as internal sampling keys. Numeric2/10 order is native numeric order, while text01/1 remains text. Preflight exposes the same ordered groups before Run. Float64 measurement projection and possible precision merge are explicit; no arbitrary-precision statistic is claimed.

## Validation

All HTTP tests used the environment's network grant.

- Broad KS valid/invalid/API-board fixture cases plus BA chart case: **10 passed**,8.48s.
- New central native-group/cohort/status tests: **9 passed**,5.72s.
- C01–C05 central/catalog/recommendation/adaptive regression: **163 passed**,22.90s.
- All39 chart API kinds plus prior mosaic contract: **83 passed**,20.07s.
- compileall and git diff --check passed.

The nine new tests cover preflight→SQL→dataframe one-sided direction/order for2/10, adjacent HUGEINT, UHUGEINT max−1/max,38-digit Decimal, Float32 and text01/1; min1 constant group and solver-free preflight; partial batch failure with Holm family3 and exact-underflow status retained in the combined table; full group source6000/eligible6000/selected5000 counts in child receipt and standalone table; explicit Float64 measurement-coordinate collapse warning. Adaptive broad fixture now uses INDEPENDENT to test one valid child plan, preserving all old independent-method inputs and assertions.

## Actual cost probe

compute-ks-cost-probe.json records small-D5000/5000 and4999/5001 exact/asymp calls. Two-sided calls took .0047–.0091s; coprime one-sided exact took .307–.466s and actually fell back to asymp with SciPy warning. Startup/RSS and1/1 constant baseline are recorded. These measured selected-array calls and25M product cap are not a universal runtime SLA or100M-row service validation.

Owned source changes: app/{analysis,charts,sql_analysis}.py; analytics/{schema,ks_two_sample_scope,scope,catalog,parameters,feature_policy,estimators,service,adaptive,preflight,feature_candidates,column_batches}.py; visualization/{contracts,service}.py. Shared valid analysis/chart/adaptive fixtures and new analytics/test_expansion_c05_contract.py are maintained. Scientific modules remain inference/visual-owned. No locale/documentation changes beyond owned validation evidence, commits/staging, or protected user-file edits.

## C05 UI precision-warning follow-up

Inference/UX found the generic Float64 fact was being shown as a plot warning even for ordinary DOUBLE measurements. KS annotation now keeps the generic fact in ks_test/notes, while the ECDF warning is conditional on known Decimal/NUMERIC/NUMBER/HUGEINT types or an integer cohort endpoint outside the safe integer region. Ordinary DOUBLE plot warning is None; source UHUGEINT measurements retain the warning. No statistics/cohort/group identity changed. Focused central9 tests, including explicit DOUBLE-none/UHUGE-warning assertions, passed again in5.15s. diff check passed.
