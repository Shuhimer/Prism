# C05 Bland–Altman backend validation

Owned changes: `backend/app/features/visualization/agreement.py` and `backend/tests/dashboard/test_expansion_agreement.py`. Central wiring, frontend, dependencies and locales were left with their owners. No staging or commits.

Tests preceded implementation and initially failed with the expected missing module. Nine direct scientific tests passed after implementation. The first HTTP run waited on the central ChartKind hook; the final network-enabled run passed after that hook was available:

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_agreement.py -q -o faulthandler_timeout=20
10 passed, 1 warning in 5.62s
```

TestClient explicitly used `additional_permissions.network.enabled=true`. The warning is the existing Starlette/httpx deprecation.

Scientific references use independent 750-digit Decimal differences, mean and sample SD. Cases include ordinary asymmetric differences, duplicate pairs, missing/nonfinite source values, large common offsets, differences of ±1e200 whose unscaled variance overflows, opposite ±1.7e308 inputs with finite mathematical differences beyond float64, minimum subnormal midpoints and constant differences. Raw-unit bias/SD/limits preserve finite text and explicit overflow/underflow status; display coordinates and reference lines use independently recorded axis factors. The fixed 1.96 limits are descriptive agreement limits, not confidence intervals.

Additional gates cover source/valid/displayed counts, invariant full statistics when display size changes, deterministic physical-source position sampling, the 20,000 full-display boundary and explicit 20,001 rejection with sample-mode recovery, HUGEINT projection warnings and all matching projected-tie/duplicate pair predicates, minimum two valid pairs, strict finite JSON, both SQL/Polars entrypoints, actual HTTP and duplicate-pair filter replay. Derived brushing is explicitly disabled in the result contract.

A coordinator review prompted an explicit finite check before raw difference text conversion, alongside a regression assertion that overflow differences retain finite Decimal text rather than `Infinity`. Actual `engine.rows` already cleans nonfinite raw differences to None; the guard also protects alternative adapters retaining inf.

Native SQL computes full finite-pair summaries. Display sampling uses existing O(k) Floyd indices and streaming row numbers with a single source scan thread; only bounded rows enter Python. It does not materialize a full Pandas frame or sort N random priorities. Reproducibility is limited to the same physical source, backend, row order and seed. Extreme dynamic-range normalization underflow is counted and warned rather than presented as exact arbitrary-precision inference.

Informational single-run payload probes, in-memory DuckDB and virtual `range` data with A=i, B=i+(i%3), measured `agreement.run` only:

| Source rows | Display mode/rows | Elapsed seconds | JSON bytes |
|---:|---|---:|---:|
| 1,000,000 | sample / 5,000 | 0.532544 | 2,484,606 |
| 20,000 | full / 20,000 | 0.364814 | 9,613,234 |

Both retained full-source valid N. JSON sizes include data, both original-value predicates, raw-unit texts and status metadata. These different workloads are not a speed comparison or production SLA. Source/result and tests are frozen for integration.

## Root-approved conditional bias residue refinement

After the actual C06 D05 discussion, a narrow numerical refinement recovered the bias contribution of finite differences lost during normalization. The prior version already returned an honest precision-limited warning; this is a numerical refinement, not a changed cohort/units contract. The explicit fixture differences `[+1e308,-1e308,1e-300]` previously produced warned bias0 rather than the independent Decimal reference ≈3.3333333333333334e-301.

Only when the existing `precision_limited_rows` counter is positive, one additional native scalar query computes `FSUM(d)` over **only** finite, nonzero, normalized-underflow differences. Decimal residual/N is added to bias and the limits are recentered. SD/full N and their precision qualifications remain unchanged. Summing before dividing avoids losing each tiny term separately. No extra query executes on the normal path and no arbitrary-precision cancellation guarantee is claimed. UI and schema are unchanged.

The regression test first failed against bias0, then passed against the 750-digit Decimal reference. It also verifies exactly one conditional FSUM query in the exceptional fixture and no FSUM query on a normal fixture. Final network-enabled command is unchanged: **11 passed, 1 existing warning in 5.82s**. Source/result frozen again.
