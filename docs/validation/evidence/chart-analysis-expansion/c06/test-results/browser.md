# C06 actual browser acceptance

The final immutable build `acaed09437d53f079a251714aedcdb4bd6dff442680d2db53c4671a1c80c01d5` passed **ten actual Chromium checks with zero application page errors** against disposable FastAPI and persisted jobs/dashboard APIs. See [raw report](../ui/browser-report.json). No routes were mocked.

Bump coverage: full-participant competition ties 1,1,3; explicit missing rank gap; high/low ordering; actual PNG/SVG downloads and UI dashboard save; native period AND entity selection replay to the other chart; explicit 21-entity cap/recovery without hidden top-k. The export driver now waits for the chart request triggered by a rank-order change to settle before opening the menu.

Welch coverage: three-group independent reference F=3.961113648764343 and p=.0767642732851859 with original Ns4/5/6; mixed valid/zero-variance/short-group feature family; all-unavailable family preserving useful descriptive output and unavailable p; saved summary/table report without an invented plot or refitting. Screenshots01/02/04/06 were visually reviewed and are functional.

A narrow source review found that switching from a sampled method could leave a blank processing-scope selection even though the Welch request correctly projected auto. The final actual browser flow switches Welch t-test to explicit sampling, then Welch ANOVA, and verifies visible scope `auto` before executing. Unsupported restored modes use the same normalization as the request. Human-readable Welch availability now replaces duplicate raw-code warnings.

A separate [four-check compact continuation](../ui/compact-polish/browser-report.json) on this same final build verifies physical400×300 metric visibility, keyboard disclosure access and explicit underflow/fallback/budget states. Read-only inspection measures a real **130px** ECharts mixture grid; the axis name and legend are visibly separated. These are follow-up regressions for C05/C04, not four new C06 feature gates. The earlier accepted C05 full16 checks retain their original immutable build receipt.

Final PNG04 and compact09 were visually reviewed after the fixes: unavailable-group statuses remain clear, the Run action remains accessible, the mixture legend no longer overlaps its axis name, and inference metrics remain visible. No additional material issue was found. The six-feature real-cluster test independently covers PostgreSQL/RabbitMQ/S3 workers, two JWT APIs, shared artifacts and permission boundaries.

Reproduce with `tools/chart_analysis_expansion_review.py --cycle 6 --dist <built-dist> --manifest <manifest> --part full --output <evidence-dir>`. The same tool's cycle5 compact part reproduces the physical widget continuation.
