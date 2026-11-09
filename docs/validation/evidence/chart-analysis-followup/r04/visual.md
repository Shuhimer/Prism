# R04 — actual cross-module proof, fixes and remaining gates

Read all five actual R03 responses, selection.md and implemented missingness, PACF, residual/streamed adapters, classifier diagnostics, diagnostic projections and corresponding frontend options/receipts. This round adds no capability to satisfy a count. It found two substantive defects and one lost semantic warning; all were coordinated with owners. Product edits waited until root lifted the actual17-widget browser hold.

## Fixed:20-column pairwise aggregation cost

The initial correct NULL-only implementation used hundreds of COUNT(*) FILTER reductions. On a materialized1M×20 integer table, original full module/default local4 threads took15.510237s with absolute peak1,218,632KiB, pre-kernel283,688KiB. Output was400 pairs/262,178JSON bytes. This was a real resource problem, not a reason to sample rows or remove the selected co_missing view.

Independently checked420 pair counts against analytic coincident-multiple counts, in fresh2-thread/256MB processes with identical materialized input: FILTER12.956009s/583,620KiB; SUM(Boolean-as-integer)0.589867s/279,300KiB; native count_if0.438012s/272,704KiB; packed-bit alternative0.877956s/287,732KiB. All counts matched. These are isolated reduction prototypes, not full-module/browser timings.

Owned fix projects original-column NULL/finite/NaN/Infinity flags once, uses COALESCE(count_if(Boolean),0), and reduces pairs over those flags. Empty-population COUNT semantics stay0; proportions stay unavailable. No row cap, approximate counts, hidden sampling, new filter operator or pattern-policy change.

Same original full-module/default4-thread case after both fixes:0.454055s, absolute peak311,624KiB, pre-kernel283,152KiB, identical262,178-byte result. Intermediate count_if-only module was2.769246s/315,600KiB. Final normal service-like2-thread/256MB run:0.816515s, kernel/process peak301,160KiB, pre-kernel283,152KiB. RSS includes imports/materialized input; DuckDB managed-buffer budget is not a whole-process RSS promise. These local observations are not SLAs or browser timings.

Final1M×8 exact-pattern case:256 full masks/30 displayed/64 pairs,0.141131s, absolute166,836KiB, pre-kernel157,236KiB,92,959JSON bytes. All256 truth masks and exact omitted counts remain tested. Reproducible production-import-only helper: `backend/benchmarks/followup_diagnostics_benchmark.py` (no executable-test imports). Its default matches2 threads/256MB, and separately reports pre-kernel/kernel/serialization-inclusive process peaks. Source creation/imports and serialization are excluded from kernel time.

Command `.venv/bin/python -m pytest backend/tests/dashboard/test_followup_missingness.py -q -o faulthandler_timeout=20` with network enabled: **9 passed in4.22s**, existing Starlette/httpx deprecation only. Independent truth tests cover NULL versus NaN/±Inf/blank, full masks,20-column pair counts, empty source, raw names colliding with internal aliases, all-missing columns and1M full counts. Actual uploaded API tests cover both views/entrypoints, incoming filters, structuredN0/None fractions and no outgoing source permissions. Native pairwise complete counts explicitly exclude numeric nonfinite values, unlike NULL-only observed counts.

## Fixed with compute: streamed residual Q-Q order/text inconsistency

Actual source VALUES(actual=1e16,prediction=0),(actual=1e16,prediction=1) has rounded Double differences tied at1e16, but exact Float64-operand residual values are9999999999999999 and10000000000000000. Original ORDER BY dr,a,p returned the latter first, producing decreasing observed QQ values and impossible Q1>Q3/negative quartile slope. This was demonstrated directly before notifying compute; no shared adapter edit by this role.

Compute implemented finite IEEE TwoDiff high/low ordering. Actual rerun now returns increasing raw rank values, Q1=9999999999999999.25, Q3=9999999999999999.75 and positive slope0.37065055…; status available. Overflowed Double differences remain an explicit unavailable SQL QQ component rather than a fabricated rank order.

Owned formatter also now rejects decreasing original-unit residual texts or impossible ordered quartiles. The independent invariant test was red (old formatter incorrectly available), then green. Final `.venv/bin/python -m pytest backend/tests/analytics/test_followup_residual_diagnostics.py -q`: **10 passed in1.49s**. This test file was moved into analytics at root's request; no old executable-test imports remain. Tests cover full metrics versus display reduction, ±3.4e308 residual text/finite coordinates, cancellation retaining1e-300 contributions in different orders, constants/signed zero/N1/subnormals, finite exclusions and missing/malformed full SQL evidence.

Actual full streaming proof under2 threads/256MB:1M evaluation rows with only the last row residual1000, prediction0. All three components available;5000 displayed scatter rows; full mean/MAE0.001, RMSE1; histogram count sum1M; QQ final rank value1000. Wall1.554504s, absolute340,608KiB including imports/materialized input. This rules out using the incidental first5000 rows as the diagnostic denominator. It is a synthetic adapter/kernel proof, not a refitted model or browser test.

Pure100k residual-evaluation bundle:5000 scatter/5000 QQ points,1.948059s,3,975,201JSON bytes, absolute136,704KiB, pre-kernel112,012KiB; imports/input and JSON scope as above. Full-cohort statistics precede display selection. The large ordinary-plot bundle is deliberate; Agent projections remain aggregate-only under their existing64k budget.

## Fixed with compute: PACF projection warning lost at rendering boundary

Native HUGEINT series1e16+(i%2), regular order0..3, becomes constant after finite Float64 projection. Actual PACF status was unavailable_constant with the warning only inside cohort, while the renderer reads top-level pacf.projection_warning. Compute now forwards that warning and explicitly names the projected measurement basis. Actual rerun preserves unavailable_constant and exposes the precision explanation at the expected top level. It no longer suggests the original varying integer column was measured constant without context.

PACF source inspection confirms biased covariance/Durbin convention, contiguous regular loader/cadence, N−2 lag bound, earlier valid-lag retention and marginal white-noise qualification. Frontend source has an explicit constant-unavailable graphic and no lag/source filters; public diagnostic projection preserves derived-residual metadata, numeric statuses and no selections. Classifier source preserves fixed-bin gaps, full-cohort AP/AUC before bounded curves, positive class and no refit. No further scientifically justified feature addition was found in this review.

## Acceptance scope

Same-run artifact selection and safe projections remain mandatory; ordinary saved plots may intentionally contain bounded display points, whereas generic Agent/public metadata must not expose individual prediction arrays or sibling diagnostics. Root independently reported the17-widget real-cluster gate passing23.92s; this role has not personally inspected those browser captures and does not claim additional screenshot, keyboard, GPU or public-view rendering proof. UX/coordinator/root own those final gates. Contrasts, fair historical winner rankings and dependent-design outer+inner validation remain explicitly deferred for the existing scientific contracts, not an additions quota. Await all actual R04 responses/root gate before R05.
