# C02 — AI, public sharing and saved paired analysis validation

Final focused command (network-enabled execution for TestClient):

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_paired_tools.py backend/tests/dashboard/test_expansion_paired_snapshot.py backend/tests/ai/test_expansion_chart_analysis_tools.py backend/tests/dashboard/test_expansion_snapshot_contract.py -q --tb=short
```

Result: **26 passed in 10.84s**. An earlier run of the C02 files plus existing `backend/tests/ai/test_agent.py` passed **66 tests in 13.78s**. One existing Starlette/httpx deprecation warning was reported.

## Critical integration correction

C01's assistant tests covered catalog and `validate_analysis`, but did not submit a real text-category `run_analysis` job. C02 inspection found `agent.submit_analysis` still enforced numeric features for every method except descriptive. Consequently chi-square and McNemar could pass preflight yet fail assistant submission.

The authorized narrow fix dispatches only `chi_square` and `mcnemar` through their existing method-specific `validate_roles`; all other methods retain the numeric guard. Both now have real provider-loop submission regressions that wait for the actual local worker job to finish. An explicit KMeans text-feature rejection protects the original behavior.

`get_analysis_result` also previously withheld every table for these new aggregate-only methods. It now exposes bounded observed/expected tables for chi-square and metrics/transition counts for McNemar. Explicit method/title allowlists protect other analyses that may include individual rows. The existing limits remain two tables, 40 rows per table and 20 columns. `table_summary` states source/returned table counts, omissions, per-table source/returned rows and truncation flags. A real 20-by-20 contingency test proves 400 cells are disclosed as truncated to 40 rows per returned table.

Recovery hints now direct the assistant to authoritative method roles and discovered positive-state tokens instead of incorrectly claiming every non-descriptive analysis needs numeric features.

## Scientific and public-route evidence

- Public preflight returns two states and N=20 while positive state is unset; an incomplete pair containing a third state does not enter discovery. Forged, malformed, wrong-type and unknown tokens remain invalid. Numeric-code states use canonical string-valued tokens.
- A deterministic provider discovers levels, selects the user's explicit `yes` state and revalidates it. A second provider loop submits real chi-square/McNemar jobs; follow-up `get_analysis_result` obtains computed aggregate counts without exposing the incomplete row's label.
- The actual public analysis route returns McNemar a=4,b=1,c=9,d=6, N=20, difference=-0.4 and exact p=0.021484375. Reversed occasions preserve p and reverse the difference.
- A background job is durably saved, attached to a dashboard and restored through public routes. Changing dashboard filters does not rerun it or reinterpret its selected positive token; an execution guard fails on accidental refitting.
- Public shared analysis routes preserve labeled heatmaps and each selected transition/metrics table while omitting private dataset/provenance fields. Only grant/SQL transport is mocked for these sharing tests.
- A real dumbbell HTTP chart uses complete pairs for both means, reports exclusions and zero-pair categories, reverses endpoints/difference correctly, and exposes only category membership selections. NULL and the literal `(missing)` remain distinct predicates. Public sanitization preserves comparison metadata and the second measure label.

Production ownership: `backend/app/agent.py` and `backend/app/features/agent_support/recovery.py` only. Added tests: `backend/tests/ai/test_expansion_paired_tools.py`, `backend/tests/dashboard/test_expansion_paired_snapshot.py`. No staging, commit or push. Real authenticated cluster verification remains the root's final gate.
