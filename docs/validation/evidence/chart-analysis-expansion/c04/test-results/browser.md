# C04 actual browser acceptance

```sh
.venv/bin/python tools/chart_analysis_expansion_review.py --cycle 4 \
  --dist /tmp/expansion-c04-ux-dist \
  --manifest /tmp/expansion-c04-build-manifest.json \
  --output docs/validation/evidence/chart-analysis-expansion/c04/ui/final
```

Fresh checkout: build the frontend and omit the private build/manifest arguments; the default is `frontend/dist`. The feature cases and disposable real-API lifecycle are persisted under `tools/chart_analysis_review`. Logs and data remain temporary. No application route was mocked.

Result: **12 checks passed, 0 page errors**, six final screenshots and a structured report containing verified build/source hashes.

The same 12 checks also passed with `--theme dark` into `../ui/dark`, with zero page errors. The report records the actual surface token `#1f1f1f`; the coordinator inspected the dark saved summary/plot image. These are 24 check executions across two themes, not 24 distinct test cases.

- OHLC roles are selected through the UI; no aggregation or bucket setting appears. The 15-row fixture reports 12 valid candles, five displayed, seven older valid rows and three separately classified exclusions.
- The selected Asia/Seoul time zone appears in real axis ticks and the virtual data period. Hollow/filled/flat candles and raw prices remain readable.
- Actual PNG/SVG downloads pass signature checks. UI save persists the chart. A dashboard selection sends only the native timestamp range to the other chart. An old duplicate outside the display window is rejected.
- A real 15000-row Gaussian mixture job fits a bounded 10000-row complete cohort; full and spherical covariance settings are selectable. The fitted and displayed counts are separate.
- One feature and one component execute with a labeled standardized strip. A constant one-component baseline explicitly states that no observed separation exists.
- Finite ±1.7e308 measurements fit and render with finite standardized coordinates. Original-unit summary overflow is visible rather than becoming a misleading zero.
- Actual UI saving and restored summary/plot widgets retain the fitting cohort, convergence and standardized projection meaning.

Coordinator visually inspected screenshots 01, 03 and 05: the time-zone conversion, density projection and numeric-range warning are legible and contained. The UX participant separately reviews the final artifact set. Broader authenticated PG/RabbitMQ/S3 sharing coverage is recorded by the root's representative cluster test, not claimed from these local UI tests.
