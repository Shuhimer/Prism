# C05 — KS and agreement integration evidence

Final network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_ks_tools.py backend/tests/dashboard/test_expansion_ks_public.py backend/tests/ai/test_expansion_agreement_tools.py backend/tests/dashboard/test_expansion_agreement_shared.py -q --tb=short
```

Result: **12 passed in 9.91s**, with one existing Starlette/httpx deprecation warning.

## KS single-feature and independent batches

- Actual provider `run_analysis`/`get_analysis_result` loops execute both a single tiny independent test and a multi-feature batch through real local background jobs.
- The three-feature fixture independently uses 190 and 200 valid observations, with a third failed feature retained in the Holm family of three. The smallest p is adjusted by three, the constant feature remains D=0/p=1, and group/source/selected Ns are not borrowed from another feature. Stale target/order/event context does not remove all rows.
- The combined aggregate table preserves raw/Holm p, p status, requested/actual p method and ordered group-count summaries. Child safe receipts retain structured group counts, selection, fallback, ties, gap, display metadata and measurement precision caveats; no raw ECDF/sample arrays are admitted.
- Actual tiny-sample asymptotic NaN triggers the announced exact fallback. Separate real jobs distinguish exact underflow zero from asymptotic approximation zero. Explicit sampling selects 20 from 200 eligible observations and retains both population and cohort group Ns.
- A real 30-feature batch verifies all 30 results and correction families fit the existing 64,000-character tool-output limit for the tested fixture. This exposed an initial 64,041-character response. Redundant raw-p child metrics were removed: raw p stays alongside its status in `ks_test`, while Holm remains in child metrics and the combined table. Duplicate selection group arrays are also omitted when the same ordered counts are already in the child receipt. No required statistical evidence was dropped.
- Real saved runs are attached to dashboards, filtered and restored without refitting. Public summary/plot/table views preserve p status, method, group order and selected cohort. Batch views preserve both safe child receipts and the fixed combined table; selected-child plots retain the original result.
- Injected private source IDs, raw sample fields, nested ECDF points and unknown combined-table columns are excluded from assistant/public aggregate output. Actual plot artifacts remain available only in the authorized public plot view.

## Bland–Altman

- Actual assistant apply requests use ordered first/second numeric roles, then render and save/reload through public routes. Difference remains B−A and derived brushing is disabled.
- A 20,100-pair population displays 5,000 points by default and five when requested, while full bias/SD/limits and valid N stay identical. Explicit full display above the 20,000 hard cap rejects; it does not silently sample.
- A duplicated original A/B pair selects both matching rows through the actual chart route. Shared permissions accept only original A AND B range predicates and reject derived mean/difference axes.
- Public chart sanitization retains raw-unit engineering scales, agreement statuses and full/display cohort metadata while removing provenance.

Production ownership: new `features/analytics/ks_receipts.py`, narrow `agent.py` KS projection and `cluster/shared_boards.py` safe KS receipt/combined-table handling. New tests are the four files in the command. Deterministic provider and sharing grant/PostgreSQL transport are mocked; public routes, SciPy, local jobs, SQL sampling and dashboard persistence are real. No staging, commit, push or locale edits.
