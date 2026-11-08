# C03 — integration evidence

## Mosaic chart gate

Network-enabled command from repository root:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_mosaic_tools.py backend/tests/dashboard/test_expansion_mosaic_shared.py -q --tb=short
```

Result: **4 passed in 5.48s**, with one existing Starlette/httpx deprecation warning.

- Actual typed `apply_visualization` provider loops validate mosaic in builder update and existing-dashboard update contexts using two text categorical roles and no synthetic numeric Y.
- The returned action is rendered through the public chart endpoint, applied through the public dashboard save endpoint, then restored with both source roles intact. The assistant action itself remains a validated client-application request; the test explicitly performs the subsequent save.
- A real 20-by-20 categorical population returns all 400 accessible cells, including 380 observed-zero cells. Tile area equals count/N. Requerying a zero cell's actual two-column predicate produces an empty population.
- Public chart sanitization retains mosaic metadata and all accessible cells while dropping private provenance.
- The shared-chart handler permits only native X/group category membership. Hidden columns and range operators reject before submission. Unsafe integer category strings and quoted labels survive accepted intersection predicates without float conversion.

New tests: `backend/tests/ai/test_expansion_mosaic_tools.py`, `backend/tests/dashboard/test_expansion_mosaic_shared.py`. No production agent edits were made for this chart-only gate. Shared grant/SQL transport and provider responses are deterministic mocks; public routes, role validation, chart SQL and dashboard persistence are real. Authenticated cluster verification remains separate.

## Fisher gate after all five actual D05 cost-addendum votes

Implemented the authorized assistant registry integration and explicit aggregate summary handling, plus a shared pure `public_fisher_receipt` helper. Both assistant summaries and shared analysis endpoints use its fixed scalar field allowlist and two-entry typed-level allowlist; unknown SQL/token fields are omitted. Numeric methods outside the registry retain their prior guard. Fisher's bounded Metrics/Observed tables retain the two-table, 40-row and 20-column limits; the separate inference receipt preserves confidence, direction and all component statuses beyond the table column limit.

Network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_fisher_tools.py backend/tests/dashboard/test_expansion_fisher_public.py backend/tests/ai/test_expansion_mosaic_tools.py backend/tests/dashboard/test_expansion_mosaic_shared.py -q --tb=short
```

Result: **10 passed in 14.95s**. Registry-change regression command over C01/C02 assistant contracts plus existing `test_agent.py`: **73 passed in 13.50s**.

Final added public-cohort and summary/plot/table receipt assertions were verified by rerunning `backend/tests/dashboard/test_expansion_fisher_public.py`: **5 passed in 13.25s**.

Late UX/public-chart integration added the already public population/eligible/selected/invalid/unselected count fields to the inference receipt allowlist. Final Fisher provider/public rerun: **6 passed in 14.43s**. Lean public plot views can therefore show the actual cohort without inventing an unknown denominator.

Verified actual provider submission of a full 10,000-valid-pair table and an explicitly requested uniform 120-pair cohort. The full result preserves p and marks conditional effects `unavailable_budget`; the cohort uses its own counts for every statistic and records 10,000 eligible, 120 selected, two invalid and 9,880 unselected pairs. Follow-up actual `get_analysis_result` tools preserve confidence choices, statuses, orientation, cohort receipts and aggregate counts.

Saved/public endpoint tests exercise five real result conditions: full conditional-component budget rejection, infinite OR/unbounded CI, floating p underflow to zero, a uniform five-pair sample losing a rare population level, and an actual static child process killed under an accelerated .001-second test deadline before any p output. No solver result is mocked for these scenarios. Timeout preserves 13 observed counts and unavailable p/effects, rather than fabricating zero statistics. The worker's full five-second cleanup/partial-output tests remain inference's separate responsibility.

All cases are real completed local jobs saved to a dashboard. Changing its filter cannot refit or alter the stored confidence/effects. Public receipt sanitization rejects injected private SQL and nested token fields. Actual sharing grant/PostgreSQL lookup is mocked; local job persistence, public routes, worker processes, count aggregation and dashboard storage are real.

Additional new files: `backend/tests/ai/test_expansion_fisher_tools.py`, `backend/tests/dashboard/test_expansion_fisher_public.py`, `backend/app/features/analytics/inference_receipts.py`. Authorized production edits: narrow `agent.py` registry/summary handling and `cluster/shared_boards.py` Fisher receipt projection. No staging, commit or push.
