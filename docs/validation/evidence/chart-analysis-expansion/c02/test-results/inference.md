# C02 inference implementation verification

Implemented files:
- backend/app/features/analytics/mcnemar.py
- backend/tests/analytics/test_expansion_mcnemar.py

TDD first run failed at import because the new mcnemar module did not yet exist. After implementation, the dedicated scientific suite passed. Final combined verification:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_mcnemar.py backend/tests/analytics/test_expansion_categorical.py backend/tests/analytics/test_expansion_c02_contract.py -q`

Result: **51 passed in 6.69s**, with one existing Starlette/httpx deprecation warning. Network-enabled execution was used for the API/TestClient contract checks. Dedicated new McNemar coverage is 21 tests.

Validated:
- a=4,b=1,c=9,d=6: N=20, discordant=10, before positive=.75, after=.35, effect=-.4, exact two-sided p=.021484375.
- Role/positive reversal preserves p and reverses effect.
- One constant occasion is allowed; both complete-pair states form the union.
- Zero discordants yield p=1 with an explicit non-equivalence note.
- State discovery uses complete pairs, excluding null/NaN/Inf while preserving blanks.
- Server-minted typed tokens preserve Decimal precision and signed-zero numeric identity, separating string/boolean/numeric states; stale tokens and over-budget tokens are rejected.
- Preflight returns actual category_levels and valid_rows even when positive selection is unset/stale.
- SQL and frame outputs agree, including precision-preserving large Decimal states.
- Source/used/excluded counts and full automatic_selection receipts reconcile.
- Full SQL aggregation of 240000 observations returns all four cell counts=60000 without collecting raw rows in a dataframe.
- Public preflight/direct/SQL execution and cohort filters work through both configured execution engines.
- sample/latest/tuning/persist and invalid role/type/state-union contracts are rejected.
- C01 categorical regression tests and central C02 contract tests remain green.

No dependency added. No commit or staging performed. Source edits remained within assigned files; requested test-results evidence is recorded here.
