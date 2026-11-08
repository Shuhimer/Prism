# C03 actual browser acceptance

The persisted entrypoint uses a disposable local API and Chromium without route mocks:

```sh
.venv/bin/python tools/chart_analysis_expansion_review.py --cycle 3 \
  --dist /tmp/expansion-c03-ux-dist \
  --manifest /tmp/expansion-c03-build-manifest.json \
  --output docs/validation/evidence/chart-analysis-expansion/c03/ui/final
```

For a fresh checkout, build the frontend and omit `--dist`/`--manifest`; the default is `frontend/dist`. `--baseline-dist` is optional and captures a prior UI when that build is available. All API data and logs use a disposable temporary directory; API processes close on success, failure or failed readiness.

Final result: **11 checks passed, 0 page errors**, seven screenshots. The structured report contains the exact bundle hashes and the supplied build-time source manifest. See `../ui/final/browser-report.json`.

- Keyboard mosaic selection; no fake numeric measure/aggregation; duplicate roles reject and recover; full 13 valid/one excluded category-pair fixture and virtual data.
- Actual PNG and SVG downloads with image-signature checks.
- Actual UI dashboard persistence. Clicking a mosaic tile sends both native category predicates and changes the other chart to the six matching observations.
- All 400 logical cells remain keyboard-selectable, including 380 zero-area cells. Selecting a zero cell produces an honest `0/20` intersection.
- Fisher's N13 result matches the SciPy reference. Changing confidence from 95% to 90% narrows the exact conditional interval without changing p, OR or cohort.
- A full N10000 balanced table retains p=1 and explicitly marks conditional effects unavailable under the component budget; the limitation is visible before Run.
- An explicit 100-of-10000 cohort computes all inference components from that cohort. Summary and plot snapshots both retain availability meaning.

Screenshot review caught a real mosaic color fallback defect: an omitted optional color duplicated the first palette entry. The implementation now filters against the resolved primary color; regression coverage and final captures also verify readable foregrounds. The earlier `ui/charts` captures are pre-fix review evidence; documentation should use `ui/final`.

The first full run stopped on a test locator: the compact result receipt deliberately omits the row count that the settings receipt displays. The assertion now targets the settings receipt. No application change was made for that test correction. The final run passed from a fresh disposable database.
