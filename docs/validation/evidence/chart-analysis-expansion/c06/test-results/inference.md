# C06 Welch ANOVA backend scientific verification

Assigned files:
- backend/app/features/analytics/welch_anova.py
- backend/tests/analytics/test_expansion_welch_anova.py

The four APIs validate_roles/run_sql/run_frame/preflight operate after independent feature batching through the dedicated full numeric-summary dispatcher, outside the categorical registry. No schema/catalog bridge was requested until the module imported, compiled and passed its first21 scientific tests.

## Actual test progression

TDD first failed because the module did not exist. Initial four-API scientific suite: **21 passed in3.94s**. The frame collector was then changed to two bounded-summary passes (bounds and Welford residual moments), avoiding per-row Decimal-key/raw-group-value lists; tests remained green. Added an actual F-tail underflow case: **22 scientific tests passed in3.01s**.

After compute's authorized central bridge, the two actual public service-entrypoint tests were enabled:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_welch_anova.py -q`

**24 passed in5.28s.**

No Agent/shared/frontend edits were made by this role; those gates are owned separately and may run only when the coordinator authorizes them.

## Scientific coverage

- Independent SciPy reference A=[1,2,3,4],B=[1,4,7,10,13],C=[3,4,4,5,5,6]:
  F=3.961113648764343,df1=2,df2=6.316418003873311,p=.0767642732851859.
- Two groups match squared Welch t, its denominator df and two-sided p.
- Group permutation, common unit/sign change and a representable common offset preserve inference.
- Exact observed-Float64 large-offset example [1e16,1e16+2]vs[1e16+4,1e16+6] gives F8,p=.10557280900008413; raw SciPy's rounded-mean variance yields F4 in the independently recorded probe.
- Per-group finite raw residuals are used before normalization; opposite-extreme subtraction falls back to scaled residuals.
- Decimal.from_float and fused multiply-add restore huge symmetric means without a fake residual from intermediate decimal rounding.
- Subnormal variances remain positive internally although raw Float64 display is null with underflow status; groups stay eligible and F8/p reference survives.
- Huge/tiny variance weights yield finite F≈441,df2≈1,p≈.0302923444; raw variance overflow/underflow is separate from inferential eligibility.
- All source groups, including n0, n1 and variance0, retain source/valid/excluded counts and descriptive statuses. Inferential component is explicitly unavailable; no epsilon, group removal or classical-ANOVA fallback is used.
- Preflight does not call the F survival function and remains runnable for structurally valid descriptive-only results.
- Native UHUGEINT max/max−1 group labels stay distinct.
- Full million-row SQL source collects only20 group summaries into Python.
- F-tail floating underflow keeps numeric p0 with an explicit underflow status.
- Both configured engines' public SQL service results agree with frame execution.
- Mixed computed/unavailable feature batches preserve child-specific group Ns, raw/Holm values and requested family size; all-unavailable batches retain family metadata and avoid generic distribution-plot wording.
- Unrelated target/order context is not included in feature/group complete-row definitions.
- Explicit sample/latest and model persistence are rejected for this full sufficient-statistics method.

The result is table-first with plot=None, preventing raw±1e308 means or unrepresentable variances from entering an unsafe chart axis.

## Actual production module million-row observation

Used the production run_sql on:
SELECT (i%17)::DOUBLE AS value,i%20 AS grp FROM range(1000000).

Observed:
- elapsed .786495s;
- source/eligible rows1000000;
-20 native group summaries collected;
- F=.00006610150847204857,df1=19,df2=368413.6842095646,p rounds to1;
- process high-water RSS346724KiB, increment over its pre-query high-water108612KiB.

RSS includes the Python/application/engine process and is not isolated client-array allocation. SQL may use engine buffers/spill; only bounded summaries leave the engine. This single measurement is not a wall-time SLA.

No dependency, locale, commit or staging change. Assigned source/test files pass git diff --check.
