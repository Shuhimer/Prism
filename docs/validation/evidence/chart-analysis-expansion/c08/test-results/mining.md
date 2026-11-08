# C08 — native interval selections, authorized hierarchy aggregates and public scope

Final network-enabled command:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_agglomerative_tools.py backend/tests/dashboard/test_expansion_agglomerative_public.py backend/tests/ai/test_expansion_gantt_tools.py backend/tests/dashboard/test_expansion_gantt_shared.py backend/tests/ai/test_expansion_catalog_wire_budget.py backend/tests/ai/test_agent.py -q --tb=short
```

Result: **64 passed in 18.98s**. Ten focused integration/catalog cases and 54 adjacent assistant regressions passed. Warnings concern the existing Starlette/httpx interface and NumPy timedelta conversion in two test fixtures.

## Hierarchical clustering

- Actual assistant validation/submission launches local background analysis for a 2,301-row, ten-feature source containing one invalid complete row. The same cohort seed reproduces selected aggregate means, while another seed changes them. Source/eligible/fit counts are 2,301/2,300/2,000; the receipt reports the actual seed and resource budget.
- Validation runs with the estimator's fit method forbidden. Strict exact mode rejects an oversized cohort; persistence, tuning, scenario reuse and incompatible Ward/Manhattan settings reject before fitting.
- Authorized assistant output admits only cluster sizes, a balanced cluster-means preview, bounded aggregate merge distances and a compact complete mean matrix. An actual twenty-cluster, twenty-feature run exposes all 400 numeric mean cells under the existing 64,000-character tool limit. The preview covers all twenty clusters and explicitly reports its 360 omitted long-form rows. No observation assignments, raw plot points, tree children or leaf IDs enter assistant output.
- Unknown injected assignment/tree/SQL fields are stripped. The saved public plot contains only its rendered one/two projection feature names and minimal convergence-free hierarchy/cohort/resource diagnostics. Hidden fitted feature names, centroids, scalers and assignments are absent. A specifically selected component-means table returns that stored artifact; its metadata does not expand the public feature projection.
- Both a one-feature constant/K=1 baseline and a ten-feature run survive actual public-route serialization. Editing dashboard filters preserves the fixed analysis snapshot without refitting.

## Gantt intervals

- Actual assistant apply/render/save preserves start/end/task/resource roles, including distinct intervals sharing display labels.
- Real nanosecond intervals exercise duplicate tuples, a native zero-duration milestone and positive native durations that collapse in Float64 display coordinates. Clicking a duplicate native tuple selects exactly its two matching rows, not a nearby third interval; all predicates use native `in` identities rather than floating ranges.
- Shared permissions expose only start/end/task/resource identity predicates. Range permission is not introduced. Public metadata contains no private provenance. A 2,001-interval source rejects the full 2,000 cap instead of silently selecting a latest window.

## Actual discovery overflow and correction

The retained provider-loop test caught a real C08 failure: `supported_features` duplicated the now-complete chart and analysis catalogs and exceeded the existing per-tool limit. Individual catalog tools still fit. The combined discovery response now returns useful current counts/category/method summaries and explicit authoritative `chart_catalog`/`analysis_catalog` pointers. The individual contracts, navigation, application permissions and original output limit remain intact. Actual provider serialization plus the adjacent assistant suite pass after the correction.

Production ownership: new `agglomerative_receipts.py`, narrow assistant aggregate reporting/discovery and shared minimal receipt forwarding. Provider services and sharing grant/repository transport are replaced in tests; actual SQL loading, sklearn fitting, local jobs, public routes, chart selection queries and dashboard persistence execute. No frontend, locale, central dispatcher, root-document, staging, commit or push changes.

## Native table replay follow-up

After the compute owner's native temporal-membership replay correction, the shared Gantt suite passed **3 tests in 5.42s**. The native-nanosecond fixture now also submits the emitted tuple through the actual shared table route and `execution.query`: duplicate tuples return exactly two rows and the adjacent singleton returns exactly one. Grant/repository transport alone is replaced; real table filtering and owner scope execute. No additional permission or production-code change was needed in this integration follow-up.
