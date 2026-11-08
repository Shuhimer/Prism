# Root independent bootstrap original-unit mean regression

Direct production bootstrap_mean.run with percentile,B999,seed12,confidence.95 and independent exact three-row cohorts exposed inverse-centered-coordinate cancellation:

| Observed values | Returned lower bound before fix | Independent required lower bound |
| --- | --- | --- |
| [1e16,1,1] | .17603584081155316 | 1 |
| [1e308,1,1] | 1.7603584081155316e291 | 1 |

The first reference is generated independently by NumPy raw resampling means and linear quantiles. The second does not rely on an overflowing NumPy sum: more than2.5% of the same seeded replicates select only the two unit-valued observations, so their means and the2.5th percentile are exactly1; every other mean is at least1. Both observed unit values are valid nativeFloat64 inputs.

The method reused centered standardized model coordinates and reconstructed each mean through a large affine center/scale. That inverse loses small raw means through cancellation. For the first input it even violates the percentile interval's convex-support property. Clipping to the observed support does not fix the second incorrect in-support bound.

Root handed the exact counterexamples to the coordinator/inference owner before C09 acceptance. A stable original-unit resampling-mean kernel and focused percentile/basic/dynamic-range tests are required, without reopening the separately validated ML standard-coordinate helper or weakening the public contract. Final green evidence will be added after an independent replay.

Root repeated both exact cases in a fresh process after the stable original-unit mean-bank repair: percentile lower bound is now**1.0 for both1e16 and1e308 inputs**. Agglomerative raw assigned-cluster descriptive means separately preserve the two unit observations asmean1. GMM retains its fitted-parameter semantics and instead reports the ill-conditioned original-unit inverse asnull/unavailable_precision withcount1; it does not silently substitute a responsibility-weighted descriptive statistic. Direct root assertions passed. Scientific and selected-public regressions are in inference/mining evidence.
