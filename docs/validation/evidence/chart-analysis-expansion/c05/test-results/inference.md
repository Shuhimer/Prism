# C05 two-sample KS scientific verification

Assigned implementation:
- backend/app/features/analytics/ks_two_sample.py
- backend/tests/analytics/test_expansion_ks_two_sample.py

The numeric service handles exactly one child measurement; existing INDEPENDENT/ColumnBatch orchestration handles1–30 requested features independently and applies Holm while retaining failed columns.

## Actual test progression

TDD initially failed because the module did not exist, then waited for central method/parameter schema wiring. Once wired, the first12 scientific cases passed in3.95s. Added public batch/native-group/precision checks:16 passed in5.95s.

A combined integration run caught two real presentation-contract issues: group source Ns in the standalone observation-count table still reflected the selected frame, and the30-feature assistant summary was41 characters over its64k budget. Compute fixed the KS-only adapter table annotation; mining removed exact duplicated child selection-group metadata while retaining the full KS group-count receipt.

Final network-enabled actual API/Agent/public run:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_ks_two_sample.py backend/tests/ai/test_expansion_ks_tools.py backend/tests/dashboard/test_expansion_ks_public.py -q`

**24 passed in10.95s**. This includes17 owned scientific/public-entrypoint cases and7 Agent/public integration cases. One pre-existing Starlette/httpx deprecation warning remains.

Late UX review separated the generic Float64 measurement statement from an actual plot precision warning. Ordinary DOUBLE/small integer plots now have no axis warning; Decimal/HUGE/unsafe-integer source projections retain the relevant warning via adapter metadata. Added direct normal-DOUBLE/no-warning and source-UHUGE/warning assertions. The latest combined files passed **25 tests in11.51s** after this correction, with the same existing deprecation warning.

## Scientific and input contracts checked

- A=[0,1,2], B=[3,4,5]: D=1, exact two-sided p≈.1, maximum gap at2 with firstCDF1/secondCDF0; greater-first-CDF exact p≈.05.
- Numeric group ordering2 before10 is consistent with one-sided direction; swapping groups/alternative has the correct symmetry.
- Tiny requested asymptotic samples [0]vs[1] and identical constants produce nonfinite SciPy p; the module records an announced exact fallback, requested/actual method and reason.
- Actual4999/5001 one-sided exact numerical fallback to asymp is recorded.
- Disjoint5000/5000 exact p underflow status differs from a finite asymptotic approximation returning zero.
- D0 has no-gap sign0, constants and one observation per group remain valid.
- D/p use all selected observations; ECDF display thinning retains the actual critical-gap location in both groups and stays under2000 points.
- Raw backend measurement coordinates are retained; the authorized shared frontend finite-domain helper handles engineering display scaling without changing inference.
- Native group identifiers stay exact: numeric2/10, adjacent signedHUGE values, UHUGEINT max/max−1, numeric-looking strings01 versus1, and Float32 category display keys.
- Measurements explicitly use finite Float64 projection. A UHUGEINT measurement pair collapsing to the same projected value yields D0/p1 with precision metadata; this is never described as arbitrary-precision source inference.
- Missing/nonfinite measurement exclusions and group raw/eligible/selected Ns are reported per child.
- Both configured execution engines' actual public independent-column batches preserve partial failures, child-specific Ns, family size3, raw/adjusted p and visible method/status summary fields.
- A12k-input automatic run selects10k within-group observations; both receipt and exported group-count table retain source/eligible totals12k and selected totals10k.
- Unrelated source context does not alter measured+group complete rows; unsupported persistence/latest/invalid roles are rejected.
- Actual Agent30-feature family summary and public saved snapshots preserve bounded safe aggregate statuses/modes/group Ns while excluding raw ECDF/sample values.

Actual cost probes are recorded by compute in c05/test-results/compute-ks-cost-probe.json. They show the selected10k/product25M workload, including real exact-to-asymptotic fallback; they are observations, not a wall-time SLA.

No dependency/locale/commit/staging change. Assigned source/test files pass git diff --check.
