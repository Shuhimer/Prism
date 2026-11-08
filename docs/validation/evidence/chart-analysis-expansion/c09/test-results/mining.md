# C09 — CI-only families, selected public intervals and native directed edges

Final network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_bootstrap_tools.py backend/tests/dashboard/test_expansion_bootstrap_public.py backend/tests/ai/test_expansion_network_tools.py backend/tests/dashboard/test_expansion_network_shared.py backend/tests/ai/test_expansion_catalog_wire_budget.py backend/tests/ai/test_agent.py backend/tests/dashboard/test_expansion_mixture_public.py -q --tb=short
```

Result: **63 passed in 24.67s**, with the existing Starlette/httpx deprecation warning. This includes seven focused integration/catalog cases, 54 adjacent assistant cases and two prior GMM public-scope regressions.

## Bootstrap inference and bounded assistant reporting

- The actual assistant catalog/preflight/submit/provider loop runs a thirty-column family with 29 successful columns and one failed N=1 column. The requested family size remains thirty; the resource policy selects 333 rows per eligible child from each 400-row source, including when another child fails. Actual preflight reports the same family size. Strict exact mode rejects this oversized requested-family workload.
- All thirty interval/status/failure rows remain available in the combined assistant table. Indexed authorized detail preserves the parent's pointwise family receipt and complete per-column numeric/method/cohort/budget receipt. Failed-column detail returns its explanation without fabricated metrics or intervals. Job authorization precedes arbitrary index resolution.
- Actual seed repetition is deterministic. Changing replacement seed changes its reported RNG control while preserving the observed mean, selected N and source cohort seed42. Basic bounds are not clipped to observed support. Constant N>=2 yields a valid zero-width empirical interval; extreme original-unit bounds preserve null/overflow/text instead of fake finite numbers.
- Preflight executes with the resampling module forbidden. Declared time-dependent design, latest mode, model persistence and scenario reuse reject. No p-value, Holm or significance fields appear in CI tables/cards.
- Unknown injected replicate arrays, metric extras, source SQL and raw observation columns are stripped. Intentional mean/lower/upper cards are reconstructed from the explicit safe receipt, including status/text, rather than forwarding arbitrary metric dictionaries.

## Two real output-budget failures and their corrections

The first post-bridge provider run caught a thirty-feature result overflow. The assistant projection now avoids duplicating mean/bounds/text in both child metadata and the complete combined table; invariant precision/budget prose appears once, while per-child N/seed/status/numeric budget and indexed detail remain available. A strengthened actual preflight assertion then caught another overflow: validation had duplicated its full feature/execution/resource policy for every child. A bootstrap-only assistant projection retains all thirty eligibility/error/cohort reports, combines warnings and shows the common requested-family budget once. HTTP validation and the existing 64,000-character tool limit are unchanged. Final actual provider calls, all three catalog tools and the adjacent assistant suite pass.

## Public saved intervals

- Actual constant and overflow jobs are saved to dashboards. Filter edits preserve their fixed snapshots with the analysis runner forbidden.
- The selected summary is explicitly a mean-CI artifact: its safe receipt/table and three intentional cards preserve both endpoints, confidence, numeric status and text. The overflow upper card remains null with its overflow/text evidence; the constant summary retains both equal finite endpoints. Low tail support, pointwise coverage and distinct cohort/replacement seed semantics survive public serialization.
- Table and plot metadata remain minimal; a table returns only its explicitly selected interval artifact, and the table-first method has no plot. A sibling feature's name/statistics, private dataset ID, raw observation, replicate array and unknown nested fields are absent from every selected-feature public view. Prior ten-feature GMM public-scope regressions remain green.

## Directed networks

- Actual assistant apply/render/save exercises count-default and explicit nonnegative weighted sum using source/target roles. A zero-weight self-loop is retained, alongside reciprocal relationships. The deterministic circle, informational nodes and disabled brush are reported explicitly.
- A mixed numeric-source/text-target fixture keeps numeric1 and text1 distinct, combines positive/negative floating-zero source aliases correctly, and emits only native source-AND-target membership conditions.
- The emitted duplicate-edge selector passes through the actual shared table route and real `execution.query`, returning exactly two rows. A weight-range attempt rejects before a second query submission; neither node-layout coordinates nor weight become selectable permissions. Public graph metadata preserves its policy receipt without private provenance.

Production ownership: explicit `bootstrap_receipts.py`, narrow assistant CI-only reporting/preflight projection and selected public artifact forwarding. Grant/repository/provider transport is replaced in tests; actual SQL loading, replacement resampling, local jobs, public routes, native filtering and dashboard persistence execute. Renderer geometry, direct scientific references and request-local family concurrency probes remain the visual/UX/inference/compute owners' separate gates. No frontend, locale, central dispatcher, root-document, staging, commit or push changes.

## Numerical follow-up delta verification

After the source owner's numerical corrections froze, the relevant CI/GMM/agglomerative provider/public/privacy and catalog-wire delta suite passed **17 tests in 31.59s**. The unchanged 63-case suite was not repeated. Explicit bootstrap budget forwarding now includes `row_workspace_bytes`; the existing `replicate_bank_bytes` field preserves the actual long-double bank size without assuming eight bytes per value. Authorized GMM mean status forwarding preserves `unavailable_precision`, and both authorized/public diagnostics preserve the harmless `raw_mean_precision_limited_count` scalar. No fitted arrays or hidden feature names were added to public diagnostics. Actual thirty-column CI preflight/results, indexed failures, constant/overflow public summaries and previous ten-feature GMM/cluster-profile privacy gates remain green after the source changes.
