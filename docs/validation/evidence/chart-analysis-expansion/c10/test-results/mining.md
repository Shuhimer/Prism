# C10 — final QQ and hierarchical-density integration

Focused network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_density_tools.py backend/tests/dashboard/test_expansion_density_public.py backend/tests/ai/test_expansion_qq_tools.py backend/tests/dashboard/test_expansion_qq_shared.py backend/tests/ai/test_expansion_catalog_wire_budget.py -q --tb=short
```

Result: **9 passed in 7.55s** after the public bridge. The pre-bridge TDD run had eight expected schema/kind/parameter rejections and one passing catalog-wire check; no scientific failure was inferred from those unavailable public contracts.

Adjacent regression command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_agent.py backend/tests/dashboard/test_expansion_mixture_public.py backend/tests/dashboard/test_expansion_agglomerative_public.py -q --tb=short
```

Result: **58 passed in 10.45s**. Combined verification covers 67 passing cases, with the existing Starlette/httpx deprecation warning. No source edits occurred between the focused green run and the adjacent regression run.

## HDBSCAN: actual provider, budget and reporting

- The real catalog/validate/submit/provider loop launches installed sklearn HDBSCAN with leaf selection, explicit minimum samples, standardized selection epsilon and source cohort seed7. A 2,101-row ten-feature source has 2,100 eligible complete rows and fits 2,000. Repeating seed7 reproduces the selected scatter artifact; seed19 changes it. The source seed does not become an estimator random state.
- Preflight runs with `HDBSCAN.fit` forbidden. Oversized strict exact mode, latest execution, model persistence, tuning and scenario reuse reject without fitting; an effective minimum-samples value above selected N is reported invalid rather than clipped.
- A sixty-group, twenty-feature source produces more than fifty density clusters. The actual assistant result includes all fifty profiled clusters and their complete 1,000-cell compact numeric mean matrix within the existing 64,000-character limit. Omitted cluster counts and omitted clustered-member counts remain separate from noise. Profiled members + omitted clustered members + noise equals fit N.
- Authorized output admits bounded density-cluster/noise aggregate tables and a compact raw descriptive mean matrix, not the 1,000-row repeated-name long table. Nonfinite mean statuses remain in aligned aggregate status arrays; at most forty detailed nonfinite text records accompany explicit omission counts. Observation assignments, membership vectors, raw trees, unknown injected strength columns and private SQL do not enter assistant output.
- All three actual discovery tools fit the unchanged output cap. HDBSCAN settings and the installed self-inclusive minimum-samples convention remain discoverable.

## Public selected artifacts and saved snapshots

- Real jobs exercise valid all-noise N=3, allowed constant one-cluster/one-feature and ten-feature cohorts. Noise remains within fit N and differs from invalid-row exclusions. All-noise does not become a failed analysis or fabricated cluster0.
- Actual dashboards save these results. Filter edits run with the analysis entrypoint forbidden, and stored snapshots remain identical.
- Public plots reveal only their rendered one/two feature names, aggregate noise/cluster/omission diagnostics, source/cohort/resource settings and stated membership-strength denominators. Hidden fitted feature names, raw mean profiles, assignments, scalers, tree state and nested private fields are absent. A specifically selected means table returns only its stored aggregate artifact, with no expanded projection metadata.
- Prior GMM and agglomerative public-scope regressions pass after adding the new method branch. Portable fitted model state remains unavailable through public diagnostic receipts.

## QQ: full ranks, native ties and shared permissions

- Actual assistant apply/render/save processes 6,000 observations split between two groups, rendering twenty deterministic points. Full valid N and per-group N=3,000 remain unchanged; both native tail ranks1 and3,000 survive in each group. Hazen plotting positions, full type7 quartile reference policy and full-sort/spill cost are explicit.
- A Decimal source above 2^60 distinguishes adjacent native values despite merged Float64 display coordinates. The emitted native measurement predicate for the duplicated value plus a NULL-group predicate replays through the actual shared table HTTP route and `execution.query`, returning exactly two rows.
- The same source preserves a separate literal `NULL` group, a constant group and a singleton diagnostic. Native tie count is two; rank is not represented as row identity. Shared permissions grant only native measurement/group membership, and an attempted measurement range rejects before another submission. Synthetic theoretical-normal X never becomes a filter permission.
- Public QQ metadata preserves native rank/group/reference/precision policies while removing private provenance. The saved builder configuration has measured Y and no fabricated source X.

Production ownership: new `density_receipts.py`, narrow authorized assistant aggregates and artifact-scoped public density diagnostics. Providers and sharing grant/repository transport are replaced in tests; SQL loading, sklearn fitting, local jobs, shared HTTP routes, native table filtering and dashboard persistence execute. Source science/cost probes, renderer/UI interaction and root real-cluster checks remain their owners' separate gates. No frontend, locale, central dispatcher, root-document, staging, commit or push changes.

## Installed-runtime compatibility follow-up

The actual browser/source review exposed an installed sklearn failure for leaf selection with positive selection epsilon. The source owner now rejects that combination explicitly in no-fit preflight instead of silently switching selection methods. The successful assistant fixture was changed to EOM with positive epsilon, and the same real provider loop now also requests validation of leaf+positive epsilon and verifies the invalid response/reason. Leaf with zero epsilon remains covered by the many-cluster fixture. The narrow affected density-provider/preflight suite passed **3 tests in 6.93s**; the unchanged 67 cases were not repeated. No integration production-source change was needed for this follow-up.

## Full-suite stale-tool fixture correction

Root's full backend run identified `test_agent_receives_aggregates_without_boundary_keys`. The exact targeted rerun reproduced an `AttributeError`: its ad hoc `SimpleNamespace(job_id=...)` lacked the newly optional `column_index` field. The fixture now constructs the actual `AnalysisResultTool(job_id=...)`, whose default `column_index=None` represents the real wire contract. No production change was needed, and all breakpoint/aggregate-table/private-boundary-key assertions remain intact. The entire change-point module then passed **53 tests in 9.17s**, with its existing ruptures constant-covariance warning.
