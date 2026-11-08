# C04 Gaussian mixture scientific verification

Implemented assigned files:
- backend/app/features/analytics/gaussian_mixture.py
- backend/tests/analytics/test_expansion_gaussian_mixture.py

The new numeric method uses the existing service run(frame,request,features,result). It is outside the categorical aggregate registry and uses compute's pure Gaussian-mixture policy helper.

## Actual verification

TDD first run failed because the new module did not exist. Initial scientific implementation: 10 tests passed in3.24s. Added public SQL/frame entrypoints and complete-row/display-cohort checks: 13 passed in5.01s.

After coordinator review, all point coordinates were changed to the actual fitted standardized space to avoid ECharts axis overflow for finite ±1e308 features. Raw means/covariances remain in original-unit tables. Both plot.coordinate_space and mixture_model.plot_coordinate_space disclose this. The first combined run caught three public/agent receipt failures caused solely by the newly added coordinate-space field missing from the safe whitelist; mining fixed that helper.

Final combined check, network enabled for API/TestClient:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_gaussian_mixture.py backend/tests/ai/test_expansion_mixture_tools.py backend/tests/dashboard/test_expansion_mixture_public.py -q`

**20 passed in7.42s**, one existing Starlette/httpx deprecation warning.

Central C04 policy/API regression:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_c04_contract.py -q`

**8 passed in5.84s**, same pre-existing warning.

Total distinct checks across these files: **28 passed**.

Late scientific review clarified the actual forward transform of constant dimensions. They now explicitly use original-unit centering and unit scale before fitting, rather than leaving an implicit max-absolute prescale in that branch. New independent mixed-variable/constant tests reconstruct the affine transform and full/spherical raw covariance at constant values7 and14. The combined suite then passed **22 tests in8.06s** (15 owned scientific/public-entrypoint tests plus7 Agent/public tests), bringing the distinct total including the unchanged8 central checks to **30**. All fitted z-values, covariance conventions and stored scaler metadata now agree explicitly.

## Scientific coverage

- Independent sklearn fit for all four covariance types with same selected cohort/options; component permutation aligned using minimum-cost matching.
- Same-cohort final score_samples log-likelihood, AIC/BIC and correct free-parameter counts, without equating the EM lower bound with final score at nonconvergence.
- Component weights, posterior entropy/maximum-responsibility aggregates agree with independent sklearn values.
- Original-unit means and covariance inversion for full/tied/diag/spherical; spherical standardized covariance becomes anisotropic in unequal original units.
- One measured feature and one-component constant baseline are valid; constant features and responsibility1 are not portrayed as discovered groups or calibrated confidence.
- Near-singular data, mixed constant features, explicit nonconvergence warnings and finite model outputs.
- Stable max-absolute prescaling prevents StandardScaler overflow for ±1e308; unrepresentable original-unit covariance values carry explicit null/overflow status while fit/likelihood remain finite.
- Standardized projection coordinates remain finite and modest for those extreme inputs; one-dimensional results use a labeled observation strip.
- Complete-row exclusions, selected fitting budget, fitted rows and bounded displayed rows are distinct.
- Both configured engines' public SQL execution agrees with direct frame execution, preflight never calls fitting, stale target/group/order do not alter the selected feature cohort, and real cohort filters act before fitting.
- Automatic20k-input selection fits10k complete rows while displaying at most2k points.
- Persistence/tuning and too many components for distinct observations are rejected.
- Actual Agent submission and public saved snapshots preserve safe aggregate component/scaler/covariance/convergence receipts without exposing assignment/responsibility rows.

Fit/scoring uses threadpool_limits(1). The joint100M work proxy and measured covariance timings are documented by compute; it is a structural budget, not a wall-time guarantee.

No dependency, locale, commit or staging changes. Assigned source/test files pass git diff --check.


C08 authorized follow-up: actual large-offset scaling bug in the new GMM was repaired through shared finite-anchor coordinate preprocessing (Agglo/GMM only). Four covariance-form translation tests confirm diag5.000005/.25000025, full/tied offdiag.5 under exact1e16 shift; constants and opposite extremes remain covered. Combined owned38 passed7.70s and focused two-model safeAI/public12 passed10.20s. Details and numerical scope are recorded in c08/test-results/inference.md.
