# Result reuse, evidence and authorization

English · [한국어](result-contracts.ko.md)

Use the [production readiness checklist](../operations/production-readiness.md) for operational acceptance.

| Contract | Behavior and verification |
| --- | --- |
| F00 Installation and CI | The development lock includes runtime pins. Tests check declared versions, retryable versus permanent readiness failures, new virtual environments with pip check, both query engines, real cluster services, non-root read-only images and Helm rendering. |
| F02 Result to dashboard to schedule | Sending a result navigates to and focuses the destination widget for placement. Schedule settings open with that board selected. A real-API browser test checks navigation without sending email. |
| F01 Data evidence | Chart, table, pinned analysis and saved AI outputs record input and condition tokens, calculation time, data freshness when known, rows used/excluded and sampling. Tests cover changed conditions, unrelated pins, legacy missing evidence, public projections and report rendering. |
| F04 Changed direct inputs | A prepared output identifies changed, unchanged or inaccessible direct parents. Rerun the saved recipe explicitly to produce a new output while retaining the old one. Verified with a refreshed SQLite source. |
| F06 Semantic metadata | Observation unit, column units, business description, declarer and revision support stale markers and conflict detection. Concurrent writes against the same revision allow one successful update. |
| F07 Statistical comparison | Compare inputs and settings from two saved runs. Welch results record the direction of the mean difference, 95% CI and degrees of freedom. Warnings remain visible in analysis widgets. Tests compare against SciPy and cover older evidence. |
| F08 Common holdout regression | OLS, Ridge and the training-mean baseline use identical complete cases, training/test indices and training-only scaling. Tests verify disjoint splits, RMSE, MAE, R² and rejection of unsupported observation structures. |
| F09 Saved AI explanation | Explicit generation and regeneration save evidence, model and provider token usage. Reopening does not call the provider. Condition changes produce a warning. Tests cover deterministic responses, concurrent budgets and retention. |
| F10 Access and public views | Operations recheck current data and workspace permissions. External views strip internal identifiers, versions and model settings. Revoked sharing denies access to saved explanations. |
| F11 Return to jobs | Recent jobs link to input snapshots, generated data, analysis and AI results and delivery identifiers. Tests use two APIs to reopen results and deny out-of-scope reads. |
| F12 Timing | Diagnostics report client queue/request/polling, server compute, job queue/attempt/execution, chart submission/next frame and process peak RSS. Each tab retains up to 200 privacy-preserving records. |
| F13 Regression and connectors | Contract tests, browser CI, twelve locales with English fallback, legacy results and connector capability tests define coverage. [Connector guarantees](connector-guarantees.md) |

## Screen behavior

Reports default to fit-to-width and adapt to viewport changes. Long canvases scroll vertically. Switch to fit-all, manual zoom or pan without changing stored object geometry. Virtual tables retain previous page dimensions across range requests and reset on dataset or filter changes to avoid viewport/request loops.

## Where to find these actions

- Send a chart or analysis to a dashboard, then select **Place in dashboard**.
- Open **Schedule this dashboard**. Save and send permissions and revision checks still apply.
- Check input changes and reuse recipes in **Data → Data preparation**. Declare units under **Data meaning and units** in Data exploration.
- In statistical analysis, choose **Shared-holdout regression comparison** and declare the observation unit. Compare stored run settings with **Compare analysis conditions**.
- In an AI widget choose **Generate and save** or **Regenerate and save**. Filters, reopening and language changes do not trigger regeneration.
- Open recent jobs from Data management or Data preparation. Open **Performance diagnostics** in display and analysis settings.

## Scope

Regression comparison supports one random holdout for independent observations. It does not choose a winner, retrain or publish a model. Review upstream leakage yourself. Semantic data records user declarations. Input tokens identify the versions and definitions used, without certifying freshness or synchronized source timestamps. Older missing evidence remains unknown.

`PRISM_AI_HOURLY_CALL_LIMIT` defaults to 100 provider call attempts per workspace per UTC hour. Failed attempts consume budget. Database transactions enforce the same limit across pods. Token usage is provider-reported and may be unknown. This is a call budget, not a monetary limit. Cleanup rechecks board and history references under the same asset lock used for saving explanations.

Workspace and board policies govern access. Organization-wide dataset ACLs and row/column-level security fall outside this contract. Previously delivered attachments and issued short-lived download URLs cannot be assumed retroactively revoked.

Performance figures cover synthetic workloads with 100,000 rows, 65 columns, 5,000 categories and two simultaneous jobs. Process peak RSS covers the process, and next-frame latency measures browser scheduling. These measurements do not establish a 100-million-row or production concurrency SLA.
