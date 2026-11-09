# R04 — actual integrated statistical review

Read all five actual R03 responses and selection.md, inspected the integrated legacy/SQL/preflight/PACF adapters, mean_result, inference UI/Hotelling reference editor and existing saved/public scientific tests. Production source was kept frozen while root's real cluster gate ran; only dedicated review tests were added. Root subsequently released the freeze and assigned fixes to their actual owners.

## Actual successful checks

New `test_followup_inference_review.py` asks integration questions beyond the pure R03 tests. Sixteen actual API cases passed in the first7.08s run: one-sample/paired/Welch90% and99% intervals match independent SciPy t-test confidence intervals under BOTH duckdb and polars selection engines; primary metrics and structured receipts agree. MinimumN2 empirical-constant one-sample/paired jobs complete with degenerate bounds and unavailable t/p, preserving first-minus-second direction. Clinical feature-keyed Hotelling tests accept full-rank n=p+1, preserve feature-map permutation and independent F calculation, and reject singular/partial/extra/empty references in preflight. Calendar-month PACF uses the latest contiguous12 of20 rows, matches independent biased-covariance Toeplitz solves at every effective lag, caps atN−2, retains source/older N, creates no selections and reports constant-series unavailability through an actual200 API response.

Existing actual provider/saved/public inference artifact tests were rerun independently: four passed in4.11s. Requested confidence/null hypotheses, table/summary receipts and numeric statuses survive sharing; injected unknown fields are excluded and snapshot reads do not refit. UI source review confirms only relevant t methods expose confidence, first/second identities accompany effect direction, degenerate empirical/unavailable tests are qualified, Hotelling partial maps remain settled errors, and PACF labels its biased estimator and pointwise white-noise band. I do not claim a screenshot audit from source inspection; UX/root own the real browser gate.

## Three observed integration defects, separately traced

1. **Stable SQL Welch initially ran after an overflowing raw summary.** A registered native source with finite ±1.7e308 groups failed at sql_analysis.py's raw stddev_samp before sql_mean_summary.collect was reached. This was independently reproduced with source/profile overrides, isolating selected-adapter behavior from ingestion. Compute owns the correction: route Welch directly through stable collection, then validate group N; leave unrelated ANOVA behavior unchanged. The dedicated registered-source regression passes after the owner fix.

2. **Anchored SQL mean reconstruction erased a finite cancellation residue.** Direct sql_mean_summary.collect on A=[−1e308,1,1e308], B=[−1e308,2,1e308] returned means0/0 and effect0; exact raw Float64-derived moments give1/3 and2/3, hence effect−1/3. The manual red output was reported before any production changes by me. Compute reused bounded exact signed-mean aggregation; the actual registered-source Welch regression now passes (1 passed in2.94s), with finite effect−1/3. This is not a CI-width or representational-underflow issue.

3. **Finite extreme data could not be registered in the first place.** The end-to-end API fixture failed earlier at storage.save→register→execution.profile→storage.profile_source: raw STDDEV_SAMP in the batch SELECT at storage.py:147–151 raised DuckDB OutOfRange, mapped to generic422. This is a distinct baseline profiling blocker; bypassing it in the registered-source test does not solve user registration. Root owns the narrow profile fix because users otherwise cannot benefit from selected stable inference. The real storage/API regression is temporarily strict-xfail with its explicit traced reason, to be removed and rerun once the owner reports readiness. It must not be silently counted as a pass.

## R04 scope decision

Select the observed correctness fixes and their post-fix end-to-end gates. No additional statistical method or chart is justified by this review; the eight selected capabilities remain the relevant scope. Pure t/Hotelling/PACF kernels needed no changes during R04. Contrast families, general dependent-design validation and fair saved-run ranking remain explicitly unimplemented for the recorded estimand/family/cohort/CV reasons, not a quota.

Pending final addendum: remove the strict profiling xfail after root's fix and run all19 new API/registered-source review cases together. Product edits remain with root/compute; no staging/commits/dependencies or protected user artifacts changed by this reviewer.

## Final post-profile-fix API receipt

Root reported the narrow numeric-profile recovery ready, with its separate both-engine registration coverage. Removed the temporary strict-xfail marker and reran the complete new review file: **19 passed in6.99s**, with only the existing FastAPI/TestClient dependency deprecation warning. No xfails or skipped counterexamples remain. The original extreme-data test now performs actual storage registration, preflight, background API execution and stable Welch result assertions successfully; the separate native registered-source and signed-cancellation regressions also pass.

This closes all three observed R04 blockers through their owners' fixes. The reviewer changed only the test marker and this evidence after readiness, with no additional product/kernel edits. Source and tests are re-frozen pending the actual R05 barrier. No new capability is proposed by this receipt.
