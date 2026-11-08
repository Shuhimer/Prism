# C09 central backend validation

Central source/tests frozen after both standalone MODULE_READY/import/compile/scientific gates and the cleared C08 UI gate. No dependencies, agents, commits/staging, locales, root-owned docs or protected user-file changes.

## Contracts

`bootstrap_policy` holds pure options/validation, joint requested-family B×N×F≤100M and per-columnN≤10000. A method-specific ContextVar family_scope wraps only bootstrap column batching and preflight recursion; failed requested children remain in F, finally-reset and concurrent isolation are tested. Exact requests never silently shrink. Ordinary bootstrap requires N≥2; constant N≥2 is an empirical degenerate interval with warning. Declared time/grouped designs reject before cached scenario shortcuts; unknown independence remains an explicit unverified assumption. Unused target/group/order extras do not change cohorts.

Source-cohort selection retains seed42; h.seed controls replacement resampling only. Authoritative source/eligible/excluded counts update both child bootstrap_interval and its standalone table. CI-only combined summaries preserve scalar estimates/endpoints/status/text, method/level/resamples/seeds/tail/constant fields. Parent and successful children carry interval_family requested/success/failed counts with pointwise coverage and simultaneous=false. No p-value/Holm/multiple_testing metadata is fabricated. No observations or replicate bank are serialized.

Numeric root regression identified cancellation in an affine-normalized bootstrap replicate mean. Scientific owner fixed raw compensated fsum reduction, exact power-of-two overflow repair and bounded Decimal fallback when scaling would lose source bits; see `root-bootstrap-raw-mean-regression.md` and inference evidence. Central policy matches actual storage: main draw block≤16MiB counts int64 indices plus indexed Float64 values, separate native-longdouble mean bank (16B/value on this Linux platform), plus16×N row workspace. These are scratch/work proxies, not process-RSS or latency guarantees.

Network-only ChartConfig before-validation projection normalizes no-weight=count and weight=sum in stored requests, removes inactive legacy axes/time/resource/measures/point NaN fields, preserves population filters/title/color, and rejects explicit metric formulas rather than silently dropping them. Minimal kind/x/group requests work without a fabricated numericY. Source/target typed identities, full100nodes/1000edges, cycles/self-loops/zero/reciprocal edges and per-edge stable weighted sums are owned by visual; central grants only native source AND target `in`, never node incident OR or derived brush.

## Float replay correction

Actual finite Float64 ID1e-7 has DuckDB canonical label1e-07 versus Polars display1e-7. Incoming native canonical Float32/64 tokens now use a bounded constant-only parser plus original legacy category matches. No arbitrary01→1 conversion, new operator/schema/permissions or raw-source collection is introduced. Parsed zero is deliberately not added: plain +0/-0 string filters retain their signs; grouped network zero edges explicitly mint both aliases.

Reverse replay also needed a producer correction: bounded rendered Polars Float categories now mint SQL-canonical selection tokens while keeping displayed labels unchanged. The old displayed1e-7 token was reproduced returning0 against SQL network; the new emitted1e-07 token replays to both graph and Polars table correctly. Parsing remains limited to≤200 already-rendered labels or caller filter tokens; no source scan is materialized for conversion.

## Verification

- Pure policy/context + scientific/public initial integration: **19 passed in4.64s**; later scientific numeric corrections are independently recorded by inference.
- Explicit Float Network↔legacy-bar/table, minimal count normalization, zero aliases/strict signs and numeric-looking strings: **4 passed in4.11s**.
- Thirty-feature binding family budget/preflight (including failed child), actual CI-only SQL/frame partial batches and early workflow/design guards: **3 passed in14.80s**. Expensive thirty-child MC is isolated at the validated numeric-service boundary for this resource-contract check; actual small CI jobs and independent full-budget kernels are tested separately. Family30 cap333 is enforced in every successful child and reset afterward.
- Shared all-method valid/invalid/API→board and network chart subset: **10 passed in7.43s**.
- Relevant batch/adaptive/table/relationship/native-filter regression initially173 passed with one stale Welch fixture: it expected a missing child to fail despite C06's retained unavailable descriptives. Fixture now additionally asserts unavailable_group_size, test_rows=None, eligibleN0 and two retained zero-N groups; no product behavior or old-method assertions were weakened. Focused feature-policy plus own policy/family/replay rerun: **29 passed in15.54s**.
- Final raw numerical kernel cost from scientific owner: ordinary99.99M replacement draws8.753s, peak133452KiB including imports; huge positive near-constant overflow-repair case8.516s, peak133580KiB. No SQL/source validation/network included; not SLA or100M-source-row verification. D04 NumPy-only .8–1.3s probes are preliminary, superseded for final arithmetic throughput by these corrected-kernel measurements.
- Compile checks and git diff --check passed. HTTP/TestClient checks use authorized network-enabled execution.

## Frozen ownership

Sources: app `{analysis.py,sql_analysis.py,charts.py,polars_engine.py,polars_charts.py}`; analytics `{bootstrap_policy.py,bootstrap_preflight.py,bootstrap_family_summary.py,column_batches.py,adaptive.py,schema.py,scope.py,service.py,estimators.py,preflight.py,feature_policy.py,feature_candidates.py,catalog.py,parameters.py}`; visualization `{contracts.py,service.py}`. The SQL batch callback now forwards internal source/profile overrides so the bounded source proof is not lost at child copies.

Tests: analytics `{test_bootstrap_policy.py,test_expansion_c09_contract.py,test_feature_policy.py}`; dashboard `test_expansion_network_replay.py`; support `{analysis.py,charts.py}`. Scientific feature/visual modules, source math and their tests are owned by inference/visual; Agent/shared privacy by mining.
