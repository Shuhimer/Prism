# Charts R01 — ML/mining and safe artifact workflows

Independent source review at `832fdb1`:46 builder kinds and52 analysis IDs. This is only the first actual chart review round; no peer discussion or implementation is claimed. I propose improvements where existing semantics leave a real decision gap, rather than another chart-shaped synonym.

## Priority1: full-population versus displayed-category accounting

`sql_charts.py`'s legacy aggregate branch sorts categories and fetches limit+1, then returns the first200 combinations (radar20) with truncated/note. `polars_charts.py` has the same alphabetical truncation. In contrast, newer `visualization/source.py::bounded` rejects an oversized aggregate result. For pie/donut or other magnitude/proportion encodings, the missing quantity is not merely the number of omitted labels: omitted mass changes what a displayed proportion means. A label-order prefix can also hide the largest category. Existing ECDF's full-population denominators and missingness's explicit omitted-row counts demonstrate the stronger contract already used elsewhere.

Recommend a consistent explicit category-overflow policy and receipt: total groups, displayed groups, full aggregate total where mathematically meaningful, displayed total, omitted total and whether percentages concern the full source or selected display. Options are an honest cap error with recovery, or a clearly labeled residual aggregate for additive nonnegative counts/sums. Do not sum means, medians or arbitrary derived metrics into an invented Other; grouped/stacked totals need their own explicit policy. Preserve existing native category predicates, and do not give an omitted residual tile the identity of one original category. No new builder kind is required.

Tests should exercise201 categories with most mass in the alphabetically last category, zero/negative/signed aggregates, nonadditive means, NULL/literal labels, grouped totals, both engines and sort-triggered legacy/extended routing. Agent apply/save/public receipts must retain the denominator/omission semantics. SQL full aggregation remains O(N), with bounded output rather than hidden source sampling.

## Priority2: chart precision and point-selection policy parity

Recent QQ/Gantt/network modules preserve native keys or explicitly declare projected coordinates. Generic `visualization/points.py` renders `Source.coordinate` and creates equality ranges on the resulting coordinates; its optional rendered group is not part of those predicates. The shared `selection_roles` likewise grants only the coordinate ranges. This is a source-confirmed policy difference, not yet a reproduced bug: choosing all projected coordinate ties can be intentional. It must not be mistaken for selecting one native row or one colored group.

Review adjacent HUGEINT/Decimal values, signed zero, nanosecond timestamps and differently colored groups sharing coordinates through both chart/table engines. Either preserve native point identity where the product promises it, or expose coordinate/projection warnings plus an explicit all-projected-ties selection scope. Brushing can retain interval semantics independently of exact point clicks. Any group-scoped click needs matching source predicates and saved shared-role authorization; frontend-only filtering is insufficient. Sampling already uses a repeatable reservoir with full-mode overflow protection, so I do not propose a duplicate sampling feature.

## Cross-track chart need: plot existing model evidence correctly

`features/analytics/survival.py` represents Kaplan–Meier as scatter even though its own notes correctly describe survival estimates and tied events. A step-after survival view with at-risk/event/censor context answers the actual time-to-event reading task better than disconnected points or smooth interpolation. This should extend the existing analysis artifact using available line/step machinery, not invent a generic builder survival kind. Preserve the full selected estimation cohort before display reduction, tied-event convention, right-censoring assumptions and explicit data alternative. Censor marks require actual aggregated censor counts; never manufacture them from event counts. Shared output must contain only the selected stored survival artifact, without raw subjects or refitting.

PCA loadings and other model-table visualizations may also merit selected result views, but their ownership belongs with analysis artifacts; generic source heatmaps already exist. A live builder cannot silently treat a model table as a new source dataset. Prefer a typed immutable artifact selection over hidden materialization or another duplicate chart name.

## Addition/removal opinion and acceptance

No new builder ID is independently required by this role's R01 findings. Existing KDE/violin, intervals, density charts, QQ, ACF/PACF, missingness and diagnostic result views already cover several tempting additions. Do not remove them merely because their geometry overlaps; remove or replace misleading truncation/selection behavior if actual tests confirm it. Exact missingness-mask selection remains unsupported without an explicit observed/NOT-NULL filter design; informational cells remain honest.

All selected changes need real Agent apply/render/save, authorized incoming-filter and native replay tests, public selected-artifact isolation, settled recovery and bounded output/render evidence. No product edits or browser/testing claims in this source-review round. Protected distribution-review and benchmark artifacts remain untouched.
