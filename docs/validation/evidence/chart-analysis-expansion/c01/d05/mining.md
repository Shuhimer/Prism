# C01-D05 — final acceptance vote

**Accept with integration gates.** ECDF aggregates all projected DOUBLE observations: exact at <=5,000 total grouped points, otherwise common finite <=60 bins across <=12 groups. Approximation and precision warnings must survive public serialization. Chi-square uses exactly two categorical roles, full auto/exact counts, uncorrected Pearson and rectangular heatmap labels; reject sample/latest, persist_model and tuning.

After implementation assignment I own AI/shared/dashboard integration tests and necessary agent/shared allowlists, excluding central numeric dispatch and frontend.

Planned paths: `backend/tests/ai/test_agent.py`, `backend/tests/ai/test_agent_http_integration.py`, `backend/tests/dashboard/test_shared_saved_filters.py`, and a focused dashboard snapshot test following `backend/tests/cluster/test_analysis_runs.py`. Inspect `backend/app/agent.py`, `backend/app/cluster/shared_boards.py` and sharing response sanitizers before extending allowlists.

Gates: assistant text/structured method acceptance with numeric category codes; ECDF measured-y/group permission enforcement; public ECDF representation, approximation/projection warning and axis-label preservation without private source identifiers or unrestricted provenance; public chi-square x_labels/y_labels and four-table preservation; unchanged saved analysis after source/filter edits, with fresh-run contrast. Assertions must inspect actual public responses and independently calculated counts.

Deferred: OHLC, ACF, GMM and seasonal decomposition; automatic Fisher/Yates, arbitrary-precision ECDF and predictive simulation remain outside C01. No source changes before explicit assignment.
