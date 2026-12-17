# Development validation records and reproduction

English · [한국어](README.ko.md)

[Evaluate agent quality offline or with a live model](agent-quality.md)

This directory contains dated development reviews and reproduction procedures. Each report's counts, measurements, and screenshots apply to its own commit and environment. Historical reports retain their original language. For current instructions, see the [user guide](../product/user-guide.md) or [installation guide](../install/README.md).

- 2026-11-17: The [introductory statistics review](statistics-guidance-review-20261117.md) used the actual interface and statistical references to introduce a question- and design-driven path before the expert catalog.
- 2026-11-16: The [30-round response-time review](latency-ux-review-20261116.md) distinguished UI feedback, time to first result, and completion of long analyses against the three-second goal. It preserved statistical, authorization, and export contracts.
- The [agent analysis selection review](agent-analysis-selection-review.md) covers method selection, column selection, input validation, and execution.
- The [97-method review](analysis-model-input-result-review.md) recorded 291 effective rounds. Each method had a maximum of 30 rounds and stopped after three consecutive rounds without a change.
- 2026-11-09: The [column selection and methodology review](column-selection-methodology-review.md) covered recommendations, normality diagnostics, and method classification. It stopped after round 27 of 30, with no new improvements in the final three.

## Retaining validation artifacts

Keep test code, reproduction commands, and review narratives in Git. Repeated PNG captures, browser and benchmark JSON, logs, HTML results, and raw discussion transcripts were removed in the 2026-11-09 repository cleanup. Regenerate them under a local `.tools/`, in `/tmp/`, or as CI artifacts. To recover a historical artifact, consult Git history before the cleanup.

The cleanup retained 211 images referenced by user documentation. It moved 32 images from validation result folders to `docs/images/guide/examples/` and updated their links. Capture metadata JSON was unnecessary for installation and usage guides and was excluded. See the [developer artifact policy](../development/README.md).

Automated checks supply evidence for a specific commit and environment. Record production load, identity, connectivity, and recovery acceptance in the [production readiness guide](../operations/production-readiness.md).

| Review | Evidence and scope |
| --- | --- |
| Chart and analysis selection | [Five perspectives, up to 30 rounds, additions, proposed removals, and verification](chart-analysis-reassessment.md) |
| Chart and analysis expansion | [Ten cycles each, five perspectives and five rounds per cycle, selection through validation](chart-analysis-expansion.md) |
| 36 feature areas reviewed on 2026-11-08 | [189 recorded rounds, actual rounds per area, three consecutive clean rounds, integration checks, installation constraints](feature-audit-progress.md) |
| Ten remaining features | [Modeling, data management, home, models, permissions, settings, schedules, sharing, operations, installation](remaining-features-review-20261108.md) |
| Agent follow-up, stopped after five of 30 rounds | [Multiple questions, failed observation, blocking canceled proposals, early-stop evidence](agent-thirty-round-followup.md) |
| Twenty-round agent follow-up | [Execution, restoration, cancellation, source versions, SQL reuse, final checks](agent-twenty-round-improvements.md) |
| Ten-round agent improvements | [Context, applying responses, completion notices, mobile, receipt recovery, captures](agent-ten-round-improvements.md) |
| Agent composer and application controls | [Metadata discovery, saving settings, permissions, navigation, historical UI](agent-app-control.md) |
| Agent UX review, 2026-11-08 | [Screenshots, verification, eight priority changes](agent-ux-audit-2026-11.md) |
| Agent execution and capture | [30,000 rows and 300 columns, recovered question, analysis, eight saved objects, errors, models, mobile](agent-capture-review-20261107.md) |
| Contextual help | [Before-and-after SQL, charts, analysis, settings, keyboard and touch checks](contextual-help-design.md) |
| Detailed design review | [Task results, before-and-after screens, responsive behavior, scrolling, settings](designer-review-f09f6f3.md) |
| SQL relative dates and retention | [Time expressions, watermarks, row and duration caps, empty versions, JDBC](sql-temporal-retention.md) |
| Query dataset registration | [Live JDBC, table listing, SQL test, final registration, mobile](sql-registration.md) |
| Local service integration | [Database, files, SMTP, OIDC, distributed execution, constraints, reproduction](local-integrations.md) |
| PostgreSQL connection | [Disposable database, UI registration, SQL, refresh, timeout, reproduction](postgres-connector.md) |
| Header distributions | [Numeric intervals, multiple text values, search and pagination popup](header-brush.md) |
| Wide-table header summaries | [Million-row, 300-column capture and row retrieval while summaries load](header-summary-large.md) |
| Table interactions and summaries | [14-step capture, header sorting, filtered distributions](table-ux-audit-3b6ad5c.md) |
| Typed table controls and multisort | [Cell context menu, header filter, five sort priorities, reusable components](table-interactions.md) |
| UX with loaded data | [Task switching, metric information, table-condition summaries](ui-ux-loaded-aaf01c5.md) |
| Ten perspectives over ten rounds after dc83ecc | [24 candidates, 14 adopted, conditional, deferred, and withdrawn items](service-review-dc83ecc.md). Implementation plan based on dc83ecc. |
| Remaining UX candidates | [Type filters, missing rates, settings navigation, analysis guidance](ux-remaining-candidates.md) |
| UI audit follow-up | [Deferred distribution loading, editors, mobile reports](exploration-reporting.md) |
| Feature-by-feature UI capture | [42 analyses, 34 charts, settings, and dialogs](ui-detail-audit.md) |
| Method-specific processing and hyperparameters | [Both engines, actual models, UI input checks](analysis-controls.md) |
| Multiple change points with ruptures | [Algorithms, inputs, agent, dashboard, themes](change-points.md) |
| Detailed UI recheck | [Screen-level findings, changes, verification](ux-detail-followup.md) |
| Prediction simulation usability | [Design changes and browser checks](simulation-design-review.md) |
| Service recheck, 2026-11-06 | [Test suite, localization, browser checks](service-recheck-20261106.md) |
| Conditional priorities | [Delivered scope and verification for B01–B05](conditional-improvements-20261106.md) |
| Service improvements | [A01–A16 implementation, checks, remaining scope](service-improvements-20261106.md) |
| Service improvement plan | [Ten perspectives, ten rounds, implementation plan and acceptance criteria](service-improvement-debate-20261105.md) |
| Admin connections and service UX | [Changes and verification in the running application](admin-connections-ux.md) |
| Modules, both engines, browser, cluster | [Development guide](../development/README.md) and GitHub Actions for the recorded commit |
| Parquet with 100,000,001 rows | [Measurement scope and reproduction](scale.md) for Polars and DuckDB |
| Concurrent HTTP reads of 30,000 rows and 300 columns | [Baseline and admission saturation](http-wide-baseline.md). Four and 16 clients, real API, no production SLA. |
| Representative local load | Historical measurements from the recorded run |
| Synthetic load for new features | Historical measurements using `tools/improvement_benchmark.py` |
| Cluster experiments | Historical measurements using `tools/cluster_infra.py` |
| Chart rendering | Historical measurements; reproduction command below |

JSON measurements refer to the original run. Save new results separately so their provenance remains clear. Software WebGL measurements do not demonstrate physical GPU speedups. Small-sample p95s and synthetic workloads do not establish a general user SLA.

## Reproducing chart rendering

Install development dependencies and run `npm ci` in the frontend. The full refresh order is build, user guide, chart screens, then analysis, simulation, and navigation screens. Install Python Playwright, Pillow, and Chromium. Run from the repository root.

```bash
.venv/bin/python -m playwright install chromium
PRISM_BENCHMARK_PYTHON=.venv/bin/python node tools/chart_render_benchmark.mjs --report /tmp/prism-chart-render.json
```

The tool prefers a system Chromium or Chrome. Use `PRISM_CHROMIUM_PATH` to set the executable. It falls back to Playwright's browser if a system browser is unavailable.

Each round creates fresh DOM, chart, and rendering contexts. Timings exclude network and server queries. Browser-process and shader caches may persist. Results record requested and actual renderers, driver, individual samples, and any Canvas fallback when WebGL is unavailable.

## Checking the packaged documentation

Run `python tools/check_docs.py` to check local file links. After staging new documents, run `git checkout-index --all --prefix=/tmp/prism-doc-check/` and repeat the check there. This detects accidental dependencies on untracked files. Test clean dependency installation separately.

## Regenerating user guide screens

The documentation capture uses the current application build and a disposable local catalog. Running it does not require production data, an external model, or SMTP.

```bash
.venv/bin/python tools/refresh_documentation.py
```

Install Python Playwright, Pillow, and Chromium. Set `PRISM_CHROMIUM_PATH` to override browser discovery. Keep port 18089 available. Chart and analysis checks allocate ephemeral ports by default. The runner updates the sample CSV and screenshots, then cleans up the temporary catalog and API. Blue numbered markers are documentation-only DOM annotations added immediately before capture. The historical `docs/images/guide/` workflow writes commit, viewport, language, data scope, and browser errors to `guide/capture.json`. The inventory records time, commit, runtime source SHA-256, image sizes, and image hashes, allowing pre-commit captures to be distinguished by source hash.

After changing a screen, compare the guide's markers, button names, and sample results. Capture workspace views at viewport size to avoid stretching fixed sidebars along the entire document. Reports with hidden navigation can use a full-report capture. Response surfaces can use a region capture. These local-admin screenshots do not verify external sharing, live database connectivity, model inference, or mail delivery.

Before capturing the preparation graph, the tool confirms measured nodes are visible inside the viewport. It then checks colored node borders in the image itself. A missing node triggers a short retry. Persistent failure preserves the existing guide image. Check connectors, text, and descriptions in the final image.

## Reproducing analysis and dashboard integration

`PYTHONPATH=backend pytest backend/tests/analytics -q` exercises every method available in the runtime catalog through the actual analysis API, restores saved runs, and saves and retrieves supported result formats on a board. It covers training/holdout separation, parity between safe JSON predictors and scikit-learn, numerical references for association rules and survival curves, and microsecond time series.

After `npm --prefix frontend run build`, run `python tools/analytics_acceptance.py`. A temporary API and Chromium test classification settings, cross-validation, probability simulation, dashboard persistence, and reopening. The 400-row synthetic fixture produces nine widgets and captures under `.tools/acceptance/analytics/`. To update docs, specify `--output docs/images/analytics`. External authentication, shared infrastructure, and large-scale performance require separate tests.

`backend/tests/analytics/test_response_surface.py` checks a multivariable linear reference, fixed remaining predictors, selected binary and multiclass probabilities, extrapolation, constant output, maximum grid size, invalid axes/ranges/resolution, and saved settings. `python tools/analytics_acceptance.py --surface` verifies class selection, ranges, heatmaps, 3D rotation, and persistence after saving to a board and reloading. It produces three `surface-*.png` screenshots.

## Navigation and agent context

`backend/tests/analytics/test_catalog.py` checks that every runnable method belongs to exactly one domain and verifies the HTTP catalog. The agent tool loop receives the same catalog and current screen domain without raw rows. Frontend tests verify that dashboard filters and analysis settings leave the agent context when the user changes screens.

`python tools/analytics_acceptance.py --surface --navigation` checks purpose-based method availability, preserving analyses across navigation, restoring runs, domain changes, textual agent context, dark theme, mobile menus, and saving and restoring surfaces. `python tools/improvement_acceptance.py` uses a temporary server and a mock text model. It tests six screens at widths of 1440, 780, and 390 pixels, both themes, all settings tabs, virtual table filtering, and dashboard actions.

## CI and temporary artifacts

CI runs backend tests on both engines, frontend tests, cluster tests, and an independent browser job. The browser job runs `improvement_acceptance`, `charts_acceptance`, and `analytics_acceptance --surface --navigation`. Artifacts from `.tools/acceptance/` are kept for seven days. The cluster job sets `PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PRISM_BROWSER_TESTS=1`. CI installs Chromium and propagates the test Python interpreter to child processes.

`python tools/charts_acceptance.py` writes to `.tools/acceptance/charts/` by default. To refresh chart documentation, run `python tools/charts_acceptance.py --output docs/images/charts`. The documentation-specific `capture_user_guide.py` updates tracked guides and screenshots. CI fails if ordinary acceptance tests change guide files. `python tools/capture_guide_screens.py --language ko` (or `en`) regenerates the core guide screenshots in `docs/images/{ko,en}-guide/` from the sample sales CSV; build the frontend first.

`cluster_infra.py up` fails when a state file exists but the service is missing or stopped. After successfully removing the specified test containers, `down` removes only the credentials and state files created by the tool. It preserves state for retry if the daemon fails.

## Long screens and preparation nodes

`improvement_acceptance` checks major screens at widths of 1440, 780, and 390 pixels. It verifies stable left navigation and reachable right-panel run buttons while scrolling long content. It checks AI close/send controls on desktop and mobile at a height of 700 pixels, and visible nodes after renaming preparation outputs or applying auto-layout.

The 2026-11-04 documentation run passed 104 frontend tests, the build, the browser checks above, 34 chart types, and analysis/simulation checks. A separate temporary API tested two sources, join, concat, branching, four outputs with 80/80/160/40 rows, node movement, and applying settings from a mock AI. The team regenerated 30 screenshots with the same build and checked their hashes.

## Table scrolling

`tools/improvement_acceptance.py` scrolls horizontally and vertically to the last cell in a table with 80 rows and 325 columns, and verifies a bounded DOM cell count. `tools/capture_user_guide.py` shrinks a dashboard table with 1,440 rows and expands its data details, then verifies access to the bottom, last row, and last column. The capture disables Chromium's default `--hide-scrollbars` argument. A scrollbar appears only when content exceeds the viewport along that axis.

## Detailed UI and UX review

See the [UI/UX review](ui-review.md) for checks, reasons for changes, and validation boundaries for settings, analysis navigation, preparation, and dashboards.

## Analysis input and model discovery regressions

`backend/tests/analytics/test_all_methods_contract.py` validates inputs and actually runs each method in the current catalog against both Polars and DuckDB metadata paths, with complete and partially missing data. It supplies invalid types to every method to check preflight errors. Additional cases cover five upload formats, late-appearing values, inconsistent DOUBLE flags, dates, time zones, and all-null join keys.

`tools/analysis_inputs_browser.py` uploads numeric CSV data containing blanks, triggers a paired-test variable count error, corrects it, and completes the analysis. It checks HTTP URI validation, discovered and manually entered models, and optional tokens against synthetic discovery responses. `backend/tests/ai/test_model_discovery.py` verifies optional tokens and redirect blocking with a real local HTTP server. These tests do not measure commercial-model inference quality.

`tools/sidebar_library_browser.py` uses 250 synthetic datasets and 200 dashboards to test virtual scrolling, reaching the last item, search and sort, resizing and restoring the list, keyboard tab switching, and small-screen layout. It does not benchmark reading the underlying data.

`tools/column_search_browser.py` tests immediate typing over 351 columns, Enter during Korean IME composition, arrow keys, Enter/Escape/Tab, multicolumn search, and mobile layout. `tools/model_registration_browser.py` discovers models from a local HTTP provider, verifies encrypted token storage and retrieval, and tests guidance for a missing encryption key. Internal production model servers require separate connectivity checks.

`tools/agent_actions_browser.py` tests tool validation, creating and modifying builder state, creating and automatically arranging a dashboard, saving to the server, recommendations, and stale-screen protection. Its deterministic provider verifies application behavior without measuring LLM instruction-following quality. `test_point_sampling.py` covers full and sampled scatter queries, filters, missing values, and limits on Polars, DuckDB, and the extended path. `tools/scatter_scope_browser.py` checks full display of 6,001 points and saved dashboard settings.

`python tools/improvement_acceptance.py --agent-only` runs the agent UI workflow independently. It creates and modifies charts, changes an existing dashboard title and chart, applies a filter with linkage disabled, prevents double manual application, and checks navigation guards during model waits and dataset reads. `backend/tests/ai/test_agent.py` and `frontend/tests/ai/agentContext.test.mjs` verify that applied results survive subsequent model failures, real application history reaches the model, and autosave version changes are distinguished from actual content changes. Cluster snapshot unit tests do not exercise a live cluster deployment.

`python tools/improvement_acceptance.py --dataset-delete-only` checks deletion protection, unlinking references, source and downstream join impact and recovery, dashboard object removal, and mobile confirmation with the actual API and browser. The separate agent check follows a request to create a chart from a text response through execution reconfirmation to UI application. It checks screen-specific generated prompts, Enter/Shift+Enter/Alt+Enter, IME, and five-line scroll behavior. Backend AI tests check truncated-response diagnostics, output-token settings applicable to the recorded version, and the `agent_prompts` worker branch. Documentation captures 18 and 19 originate from that independent check and can be regenerated with `refresh_documentation.py`.

### Autonomous agent reports

- `backend/tests/ai/test_agent_workflow.py` follows metadata and catalog discovery, an actual descriptive analysis, return to the parent job, result retrieval, and dashboard commands for charts and analysis. It rejects incomplete, mismatched-dataset, or unauthorized results and nonexistent tables or plots, and exercises the analysis iteration limit.
- `frontend/tests/ai/agentWorkflow.test.mjs` checks real job IDs, goal retention, stopping on screen changes, invalid IDs, and iteration limits. `agentContext.test.mjs` checks mixed-widget layout.
- Run `python tools/improvement_acceptance.py --agent-only` with dependencies installed. The recorded run used `/tmp/prism-clean-12/bin/python`. It verifies two charts and an analysis table created and saved from one request using a real API, engine, and browser. Its UI screenshot was `/tmp/agent-autonomous-report.png`.

The compatible API responses come from a deterministic test provider. For a live model such as an internal GLM-5.3 server, inspect the tool trace, analysis run ID, result evidence, and final saved objects for the same request to evaluate reasoning and tool selection.

### Subtree deletion, context menus, and panels

`backend/tests/accounts/test_assets.py` checks preservation of upstream assets with multiple inputs, deletion of direct and indirect descendants, cleaning dependent objects, transitive dependencies in retention history, rejecting tree changes after confirmation, and full rollback on failure. `tools/improvement_acceptance.py --dataset-delete-only` opens the actual context menu, confirms the warning, then checks independent trash and restore states for descendants. `--agent-only` checks keyboard navigation and dismissal of canvas context menus, moving objects to the unplaced list, and placing them from thumbnails.

The deletion check injects a blocked preview and verifies that clicking the checkbox, its label, or Space toggles consent while deletion remains disabled. Fetching a fresh preview clears old consent. Giving consent again allows deletion. A blocked state without a checkbox must explain the reason and enable deletion when a fresh preview resolves the block. Backend regressions distinguish related, unrelated, and unknown-scope jobs. `--dataset-delete-only` also covers dashboard context-menu deletion and cancellation, top-of-screen deletion, persistence after reopening, preservation of datasets, restoring widgets, and removal of the sample generation button.

`python tools/improvement_acceptance.py --panels-only` checks retained list height and visibility, non-overlapping panel and workspace areas, prompt overlays, drafts across floating and separate-window modes, applying a chart from the separate window, returning when it closes, popup blocking, and split mobile layout.

`python tools/improvement_acceptance.py --ux-only` uses 1,200 rows to check six screens, every analysis category, preparation modes, and settings tabs at widths of 1440, 780, and 390 pixels. It captures light and dark themes and checks lazy queries for collapsed source tables, object menus, two-axis scrolling, filtering and sorting on a 325-column virtual table, keyboard focus, and panel bounds.

### Context menus and chart interactions

`PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 python tools/improvement_acceptance.py --context-only` starts a disposable API and uses actual browser pointer/keyboard events to verify dataset navigation, server table filters/sorting, HTTP clipboard fallback, menu bounds/scroll/focus, widget duplication, categorical brushing and clicks, and bidirectional chart/table filters. Additional drag cases cover horizontal, temporal, scatter, parallel, scatter-matrix, geographic and matrix-heatmap axes, plus radar label clicks, PNG export and a simulated viewer-role UI restriction. Fixtures use synthetic data; no production resources are modified. `frontend/tests/charts/chartInteraction.test.mjs` verifies raw predicates, grouped categories, invalid ranges and non-contiguous buckets independently of the renderer.


### Preparation UX and AI inactivity

`python tools/improvement_acceptance.py --preparation-ux-only` verifies explorer automatic/manual type previews and new-dataset saves, source preservation, 14-digit timestamps, GUI constants, step duplication/collapse, node-menu disclosure and responsive widths. It also runs the existing date-conversion workflow regression. `backend/tests/data/test_preparation.py` includes one-step inference over 305 columns; `backend/tests/ai/test_stream_idle.py` exercises real local SSE streams and Celery routing/limit configuration. Production model and distributed-worker deployment are outside these fixture tests.

### Product design reviews

- [2026-11-04 UI design review](product-design-audit.md) covers before-and-after captures for four tasks, Color Picker checks for color pairs, and layout corrections for checkboxes and model settings.
- [Icon and text review](icon-design-review.md) describes seven main workflows and checks on shared icon buttons.
- [Home and workspaces](workspace-home.md) covers switching spaces, local catalog isolation, signed membership, dashboard-only viewing, and independence between two tabs.
- [Twenty improvements after d854190](service-improvements-d854190.md) records implementation and verification scope.
- [UI/UX review after 6c7a47d](ui-ux-review-6c7a47d.md) records improvements and screenshots from that build.
- [Five additional chart and analysis rounds](chart-analysis-followup.md) records how reviewers selected, implemented, or passed on improvements without item quotas, with numerical, API, sharing, and screen checks.
