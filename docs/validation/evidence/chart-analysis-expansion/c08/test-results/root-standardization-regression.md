# Root independent representable-offset standardization regression

Synthetic observed Float64 inputs:

```python
x = [0., 2., 4., 6.]
y = [0., 1., 0., 1.]
x_shifted = [1e16, 1e16 + 2, 1e16 + 4, 1e16 + 6]
```

All four shifted x values remain exactly distinct/representable. This is not an arbitrary-precision source recovery request.

Calling the production Agglomerative validate_cohort directly gave x coordinates approximately[-1.34164,-.447214,.447214,1.34164] before the offset, but approximately[-3.33e-16,-2.22e-16,0,2.22e-16] afterward. The declared standardized feature geometry lost one variable's weight solely from a representable translation. The checked four-row partition happened to stay the same; no claim of changed partition was made for that fixture.

An independent production GaussianMixture one-component/diagonal run confirmed the same inherited new-feature bug: raw x covariance5.000005 and scaler2.23607 before offset, but covariance≈1e26 and scaler≈1e16 after offset, although the observed range remains6.

Root cause: max-absolute predivision left a near-one mean with tiny representable variations; StandardScaler's near-constant guard then selected unit scale in that intermediate space. Composing the prescale back produced a false original-unit scale and regularization covariance.

Coordinator notified with exact repro. The required correction is stable anchor residuals before safe scaling, overflow-aware fallback and truthful affine center/scale reconstruction, preserving the explicit original-unit constant-feature convention. Only the two newly added methods are in scope. Relevant all-covariance, coordinate/translation, constant/extreme and selected-public-projection regressions must pass before acceptance. Final green evidence belongs with the implementation owner's follow-up record.

Root reran the exact independent probes after the shared stable-coordinate repair: shifted Agglo x coordinates now match[-1.34164,-.447214,.447214,1.34164] within1e-13; both base and shifted GMM runs return scale2.23606797749979 and x covariance5.000004999999997. All assertions passed in a fresh Python process. The owner additionally froze38 scientific/API and12 focused AI/public tests; these overlapping counts are not summed.
