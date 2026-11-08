# C06 — Welch overview/detail authorization and bump integration

Final network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_welch_tools.py backend/tests/dashboard/test_expansion_welch_public.py backend/tests/ai/test_expansion_bump_tools.py backend/tests/dashboard/test_expansion_bump_shared.py -q --tb=short
```

Result: **10 passed in 10.87s**, with one existing Starlette/httpx deprecation warning.

## Authorized Welch reporting

- Actual provider submission runs 30 independent features across 20 groups. The real local job computes the family, an overview returns every raw/Holm/status row below the existing 64k tool limit, and a provider follow-up requests column index 7.
- Overview explicitly states omitted full group detail. Indexed detail retains all 20 bounded group aggregates and its parent family size of 30, with no raw observations. Full authorized detail uses explicit receipt/table projections rather than table-title admission.
- `column_index` is optional and nonnegative, with no global 29 cap. Existing `jobs.get` authorizes before actual stored-column bounds are resolved. A denial test proves unauthorized lookup returns its authorization error before a large index is inspected. Real jobs verify failed-column explanation/family preservation, nonbatch rejection and out-of-range rejection.
- An all-unavailable two-feature family retains family size, `no_available_p_values`, group n=0/zero-variance descriptions and unavailable p values; no null becomes zero.

## Saved and public scope

- Actual background/public routes cover the three-group reference F=3.961113648764343, df2=6.316418003873311, p=.0767642732851859; zero-variance and n=0-group unavailable cases; and extreme original-unit variance overflow with a valid internally scaled test.
- Real dashboard saves/filter edits restore unchanged snapshots under a no-refit guard.
- Shared diagnostics carry F/df/p/status, group Ns/eligibility, exclusion and range-warning information, but omit all group mean/variance/weight values and texts. Only an explicitly selected group-statistics table carries its own complete artifact. Authorized assistant detail still receives full bounded aggregates.
- Unknown raw-row and nested private SQL fields are filtered from both safe projections. Sharing grant/PostgreSQL transport is mocked, while source aggregation, jobs, public routes and local persistence are real.

## Bump

- Actual assistant apply/render/save preserves aggregation and low/high rank direction.
- A mean-aggregation fixture verifies full-participant competition ranks 1,1,3 and low-order 2,2,1; repeated input records contribute to the mean/count before ranking. Missing entity-period values remain null gaps.
- Every actual period/entity predicate replays to its source count, including rows with invalid measurements; eligible counts remain separate. Public metadata retains the full ranking policy.
- Shared handler permissions accept native period/entity intersections and reject raw measure/rank ranges. No rank brush or hidden reranking is introduced.

Production ownership: new `features/analytics/welch_receipts.py`, optional agent result index/schema and method-specific projections, plus shared minimal Welch receipt forwarding. No frontend/locales, commits, staging or push. The earlier GMM authorized-versus-minimal public split remains intact.
