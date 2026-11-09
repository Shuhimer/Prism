# Supporting reassessment browser harness

This is supporting actual UI QA, not a sixth canonical reviewer or a discussion-round record. Root selected the R03 scope below; the owner contracts are implemented and executable groups are registered. Actual execution used root-released immutable builds. Accepted coverage, exact hashes, measured geometry and transparent initial failures are recorded in [the supporting receipt](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/evidence/chart-analysis-reassessment/ui/browser.md) and its machine-readable summary.

The harness reuses the disposable local API lifecycle, immutable-build manifest/hash checks, actual Chromium navigation and jobs, notification dismissal through the normal Close button, screenshot hashes, actual PNG/SVG download verification, no-refit request listener, and physical ECharts/ZRender layout measurements. It does not mock routes or use root's cluster service ports. Root/mining's independent actual guest/cluster gates cover public authorization/isolation.

To reproduce against a built artifact:

```
.venv/bin/python tools/chart_analysis_reassessment_review.py \
  --dist <immutable-built-dist> --manifest <build-manifest.json> \
  --part full --output <evidence-directory>
```

Primary groups are charts, analyses, discovery and compact. Additional targeted continuations are listed by `--help`, including parity, native_points, affected, kde_brush and layout. Evidence defaults to `docs/validation/evidence/chart-analysis-reassessment/ui`; always choose a fresh output subdirectory to preserve history. Full runs selected contract checks, not a fixed additions quota. Initial failures and affected-path continuations remain separate evidence rather than being relabeled as new checks or rounds.

## Root-selected R03 scope

The browser cases cover these contracts once their implementation is frozen:

- Supplied-row forest intervals: label/estimate/lower/upper roles, optional reference0/1, full500-valid-row cap, duplicate lanes, data alternative, native replay, save/restore and compact geometry. An estimate outside supplied bounds is valid. No computed CI is inferred from supplied limits.
- Corrected existing distributions/percent encodings: distinct native NULL/literal group curves, unit-aware KDE bandwidth/density evidence; box full outlier counts versus bounded lower/upper-tail display; finite normalized shares for overflowing raw sums. Exact expected fields, failure/recovery rules and tolerances wait for the selected contract.
- Existing analysis workflows: opt-in Welch all-pairs contrasts with pointwise requested-confidence intervals and global feature×pair Holm family including unavailable pairs, without an omnibus gate; explicit positive-class reporting orientation; right-continuous Kaplan–Meier with time-zero survival1 and actual risk/event/censor counts; descriptive ECDF/QQ parity; one-dimensional clustering/anomaly plots and one-component PCA strips. These are corrections/extensions of existing method IDs.
- Discovery: goal searches in KO/EN, keyboard-accessible purposes/roles, correlation versus aggregate-matrix distinction, parameter meaning before Run, selected result view discovery, preserved IDs/settings and honest custom confidence wording.

Shared acceptance mechanics remain real submission and settled validation, same-run/no-refit checks where applicable, actual save/popup/restore, native-only selection policy, selected-artifact isolation in independent real guest gates, and readable400px figures with explicit numeric/status/omission evidence. No protocol round or PASS stop condition is established by this supporting harness.

Synthetic fixture sources live in `fixtures.py`; small independent references live in `references.py`. Compile/CLI checks are harness maintenance only. The runtime never uses root's cluster ports18080/81. Reports fingerprint frontend bundles and backend Python sources, capture page errors and failure screens, and do not claim a single fresh full run for later targeted-only changes. Compact screenshots wait for the report route and loaded receipts before measuring physical400×300 widgets.

## Later selected affected-path groups

- `reset`, `pca_label`: actual copy-action contexts and one completed PCA artifact across workbench/saved/read-only/popup, preserving numeric values and avoiding refits during view changes.
- `density2d`, `density_max_probe`: finite constant-axis geometry, visible tooltip, actual mouse selection and original-coordinate brush replay. The visible strip remains1px; only declared constant axes receive a6px transparent target.
- `density_offset`, `density_offset_builder`, `density_offset_chip`: represented tight-offset bin edges, requested/effective resolution, raw virtual table, finite compact geometry and native membership, incoming-filter origin replay, exact original endpoint labels. Zero-origin bins need not have the translated effective resolution; physical widths are checked against each payload's own raw interval fractions.
- `numeric_axes`, `interval_clean`: actual custom interval caps/envelope/estimate layouts and signed legacy line/area/bar finite geometry; clean primary-color legend correspondence. Read-only renderer introspection never replaces real native pointer events.
- `represented_histogram`: requested/effective raw represented edges for opposite extreme, tight and constant measurements, full source mass and independently replayed native bin predicates.
- `waterfall_prefixes`: safe raw prefixes use finite in-grid engineering coordinates and retain actual raw tooltips/native membership. Actual mouse tests keep the tooltip visible. Unsafe prefixes require a genuinely painted Exceeds numeric range sentinel; accessible aria text alone cannot pass the painted-output gate.

Later targeted group executions are separately attributed to their immutable builds in browser.md/browser-summary.json. They do not retrospectively turn the R04 baseline21 into a full run on a later artifact. A raw automatic PASS can be rejected by personal screenshot review; that qualification and the strengthened continuation remain explicit in the consolidated receipt.

The root-selected R08 `r08_representative` group is one combined flow with only three representative captures: a numeric-X line native click/middle/full-endpoint brush, core unit-aware matrix colors/production legend labels, and true NULL versus literal-label native row rectangles. The prepared optional variant groups are not automatically run; user steering explicitly excludes their sweep.
