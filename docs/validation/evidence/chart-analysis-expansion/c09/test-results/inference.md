# C09 bootstrap scientific validation checkpoint

Module `bootstrap_mean.py` is importable/compiled; no public enum was edited by this owner. Initial tests reproduced missing implementation, then passed after implementation. Direct scientific checks: **14 passed, 2 public checks deselected in2.84s**. Public bridge awaits the independent network module readiness; no HTTP success is claimed at this checkpoint.

Independent NumPy replacement draws and SciPy bootstrap references agree for percentile/basic intervals with linear quantiles. Additional checks cover seed repeatability/differences, confidence-level nesting, constants, finite complete-row exclusions, minimumN2, no-draw preflight, unsupported dependent designs, basic bounds outside observed support, original-unit overflow status/text, large translated values, opposite extremes, parent-family budget retention and low-tail resolution warning. No bootstrap replicate arrays or p/Holm fields are serialized. Output is table-first with no plot.

## Final numerical kernel and summary artifacts

Root supplied real counterexamples: inverse standardized resample means produced percentile lower bounds0.17603584 and1.76e291 for [1e16,1,1] and[1e308,1,1], respectively, when raw replacement-bank references give1. Both were reproduced as failing tests, then repaired by raw-observation compensated means. `stable_means.mean_rows` uses math.fsum, wide mean/quantile storage, exact power-of-two overflow repair only when its round-trip preserves every input, and a Decimal1100 fallback for otherwise lossy extreme rows. Mixed cancellation[1e308,1,-1e308], overflowing sums, minimum subnormal and basic/percentile bounds are covered. No interval clipping or legacy-model change was introduced.

Public summary intentionally contains three scalar metrics: Mean estimate, CI lower, CI upper, each with value/status/text. Existing minimal-public metadata stays artifact-scoped; selected summary shows its interval. Table-first output remains plotNone.

Observed fresh-process Linux99.99M-draw kernel costs: ordinary values8.753s/133452KiB absolute peak/16996KiB high-water increase; huge positive1e308/nextafter values8.516s/133580KiB absolute peak/17336KiB increase. JSON artifacts record scope and limitations. These measurements exclude source SQL/network and are not worst-case wall/RSS guarantees. Primary block counts both indices and sampled Float64; separate extended mean bank and per-row overflow workspace are explicit policy fields.

Owned bootstrap22 tests pass, including actual both-engine public execution; combined Agglo/GMM/bootstrap scientific62 checks pass. Last broader78-check run had77 passes and one integration-only receipt whitelist mismatch for a newly added harmless GMM precision-count field, corrected by integration owner; focused GMM rerun pending below. Earlier bootstrap scientific+AI/public subset26 passed21.82s after30-column preflight compaction and explicit three-card summaries.

Post-whitelist focused GMM AI/public rerun: **7 passed in6.95s**, with only the existing FastAPI/TestClient dependency deprecation warning. Compile and whitespace checks pass. Numerical/API/scalar-artifact work is frozen; no unresolved owned test failures remain.
