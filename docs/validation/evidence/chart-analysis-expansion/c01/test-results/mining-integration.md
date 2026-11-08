# C01 — AI, sharing and dashboard integration evidence

Command from repository root:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_chart_analysis_tools.py backend/tests/dashboard/test_expansion_snapshot_contract.py -q --tb=short
```

Final result: **14 passed in 6.16s**.

## Verified behavior

- The real typed assistant tool loop accepts `chi_square` on text categories plus nonordinal numeric codes, and advertises both new methods in authoritative catalogs/schema. Preflight reports 30 valid paired observations from 31 rows.
- Assistant preflight rejects missing, duplicate, single and third feature roles; sample/latest modes, prediction-model persistence and tuning.
- ECDF assistant chart validation works without a synthetic x column. Shared selection permissions derive measured y ranges and categorical group membership only. The actual shared-chart handler rejects hidden columns and invalid operators before job submission, and preserves y/group roles on accepted requests.
- A real 5,002-row Decimal ECDF uses full-population binned approximation. The public job sanitizer preserves distribution receipt, float64 projection warning, axis labels and measurement/group selection predicates while dropping private provenance.
- A real uncorrected chi-square result has a 2-by-3 rectangular plot and four scientific tables. The completed result is persisted in the local jobs store, attached to a real saved dashboard, and read without rerunning analysis.
- A fresh filtered analysis uses 21 observations; the saved result retains 30. Changing the dashboard filter configuration and revision does not change the stored result. An execution guard fails the test if snapshot restoration invokes analysis again.
- The shared analysis endpoint preserves rectangular x/y labels and each of the four selected table views while omitting dataset ID and private provenance.

## Scope

Provider responses are deterministic mocks; typed schema validation, dataset metadata, preflight, SQL analysis, ECDF aggregation, persisted jobs and local dashboard saves are real. Shared endpoint tests mock grant lookup/PostgreSQL/job transport only. They do not replace the root's final JWT/PostgreSQL/queue/object-store cluster verification. The snapshot test exercises changed filters, not a managed-source version-pointer change. No production agent/sharing edits were necessary.

Added only `backend/tests/ai/test_expansion_chart_analysis_tools.py` and `backend/tests/dashboard/test_expansion_snapshot_contract.py` for implementation validation. Earlier D01–D05 evidence remains separate. Existing user untracked files were preserved; no commit or push was performed.
