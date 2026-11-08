# C08 scientific implementation validation

Owned module: `backend/app/features/analytics/agglomerative.py`; tests: `backend/tests/analytics/test_expansion_agglomerative.py`.

Initial direct validation: 16 passed, 2 public-entrypoint checks deselected in 3.24s. Module compile and whitespace checks pass. Central public bridge pending at this checkpoint; no public API success is claimed here.

Independent SciPy linkage/fcluster references cover Ward/Euclidean, average/Euclidean, complete/Manhattan and single/cosine, comparing partitions with adjusted Rand index and merge distances/sizes without relying on arbitrary cluster IDs. Additional checks cover original-unit cluster means, affine/permutation invariance without ties, one-feature constant one-cluster baseline, selected finite complete observations, centered cosine zero-vector rejection, extreme finite coordinates, anonymous last-40 merge aggregates, no-fit preflight helper and explicit unsupported/budget rejection.

The result emits no tree child IDs, leaf indices or assignment array; the scatter is the explicitly selected fitted cohort, and diagnostic tables contain bounded cluster and anonymous merge aggregates. Resource limits are input proxies, not RSS or wall-time guarantees. Ties can produce order-dependent partitions, and linkage distances do not represent confidence.

## Final public and scientific freeze

After the public bridge, all 19 agglomerative tests pass, including actual SQL/frame execution under both duckdb and polars selection engines, filtered source cohorts and no-fit preflight. The root's real large-offset counterexample was reproduced as a failing test: four standardized coordinates collapsed toward 1e-16 despite all original shifted values being distinct Float64 observations.

Authorized repair introduced a small pure `stable_coordinates.standardize` helper used only by the newly added agglomerative and Gaussian-mixture modules. It subtracts finite anchor differences before dividing, uses zero-anchor max-absolute scaling only for subtraction-overflow columns, and reconstructs declared affine centers/scales with Decimal coefficients and FMA. Constant dimensions retain original-unit centering/unit scale. Exact shift fixture [0,2,4,6]+1e16 retains the original standardized geometry and partition; affine center is exactly Decimal(10000000000000003), with exact Float64 observation reconstruction. Fitted EM mean roundoff near a half-ULP location is tested within one original-unit ULP rather than falsely claiming arbitrary-precision fitted means.

Combined owned Agglo/GMM tests: **38 passed in 7.70s**, including four covariance forms, independent raw covariance references, constants, opposite extremes and actual public entrypoints. Focused AI/public snapshot suites for both methods: **12 passed in 10.20s** (one existing FastAPI/TestClient dependency deprecation warning). Final stricter affine reconstruction regression: **1 passed in 2.86s**. Compile and whitespace checks pass. No dependencies, legacy model transforms, commits or staging changed.

Root-authorized descriptive/fitted-mean follow-up: agglomerative original-unit cluster means now use compensated raw member means, preserving a cluster of [1,1] beside1e16 exactly as1. GMM keeps its fitted affine EM parameter semantics; cancellation below affine resolution marks the affected original-unit mean unavailable_precision with explicit note/count, without replacing it by assignment/responsibility-weighted statistics. New tests cover both. All62 owned scientific tests across Agglo/GMM/bootstrap passed in the latest broader run; the sole77/78 integration mismatch was a new harmless precision-count whitelist field, separately corrected by mining owner.
