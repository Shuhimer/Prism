# C10 HDBSCAN scientific validation checkpoint

Owned implementation `density_hierarchy.py`, scientific tests `test_expansion_density_hierarchy.py`. Tests first reproduced missing-module failure; after implementation, **12 direct checks pass in3.49s**, with two actual public-engine tests awaiting central bridge. Module compiles.

Independent installed sklearn HDBSCAN references validate eom/leaf selection and epsilon.3 partitions with label-invariant ARI, exact noise membership and strengths. Other checks cover all-noise when cluster-size>N with supported explicit min_samples, effective min_samples>N rejection without clipping, constant allowed-single-cluster behavior, one-dimensional strip, no-fit preflight, exact large-translation geometry, finite opposite extremes, missing observations versus noise, invalid settings/budget, and largest50 profiles with explicit omitted cluster/member counts while all fitted points remain plotted.

Reviewed compute's actual HDBSCAN fresh-process cost artifact, not agglomerative timings. At N2000/D20, brute default/extreme min_samples fits measured.108/.110s and roughly64MiB incremental high-water; auto extreme minimum-samples used about125MiB. Recommended fixed internal brute backend and explicitcopy=True to central owner, without adding a user algorithm control. These measurements exclude SQL validation and descriptor/network/rendering costs and are not worst-case time/RSS guarantees. Resource receipts remain selected-input work/storage proxies.

No tree IDs, per-row labels/strength vectors or prediction state enter the model receipt. The explicitly selected scatter contains its fitted points and model-strength tooltips; authorized diagnostics contain bounded cluster/noise aggregates only. Original-unit cluster means use compensated raw assigned observations.

Final internal backend is brute/copyTrue/n_jobs1, as agreed with central policy owner. Re-run with actual final options: **12 passed, 2 public checks deselected in3.89s**, no warnings. One leaf-boundary point differed when comparing brute against sklearn's auto neighbor-tree backend; tests now compare the declared actual backend on the same standardized coordinates, independently checked against StandardScaler. Backend invariance is not claimed; a result note documents floating-point/tie sensitivity. MODULE_READY sent to compute/coordinator. Public bridge remains pending QQ readiness and preceding-cycle UI gate.

## Final actual public/API freeze

After PUBLICBRIDGE_READY, focused owned scientific + actual assistant/provider + public saved-artifact checks: **20 passed in8.26s**, with only the existing FastAPI/TestClient dependency deprecation warning. Both duckdb and polars source-selection engines execute actual frame/SQL HDBSCAN, matching fit/noise counts, native filters, source/eligible/excluded receipts and validation without fitting. Focused integration also covers authorized aggregate-only summaries and minimal public artifacts.

Central owner separately measured final brute/copyTrue backend at N2000/D20: default min_samples5 .101s, extreme min_samples2000 .136s and leaf/epsilon.5 .114s, around64MiB extra high-water; artifact compute-hdbscan-final-backend-cost.json. These are observations, not worst-case guarantees. No unresolved owned tests remain; source/payload frozen.

## Browser-discovered installed-runtime restriction

The real browser exposed a data-dependent sklearn1.9.1/NumPy2.5.4 failure for leaf selection with positive epsilon. Independent direct sklearn reproduction used seed0, two100-row Gaussian blobs at[-3,0]/[3,0], sd.1, plus four outliers[0,5],[0,-5],[8,8],[-8,-8]; leaf/epsilon.1 raises TypeError: only0-dimensional arrays can be converted to Python scalars. Earlier larger random-cost probes succeeded, so successful isolated timings did not establish support for this combination.

Root authorized an explicit compatibility restriction: leaf requires epsilon0 in this installed runtime; EOM may use positive epsilon. The request is rejected in no-fit policy validation with a recovery reason, rather than silently changing requested settings or backend. UI must explain the restriction. Module also catches library TypeError as a typed422 analysis error instead of a generic worker failure. Same204-row fixture with EOM.1 and leaf0, plus typed-library-error handling: **3 passed in2.98s**. Full policy/scientific re-run follows the central gate.

Post-compatibility-gate focused27-check run:26 passed, with the only failure an existing AI success fixture that still requested the newly unsupported leaf/positive-epsilon pair. All18 owned scientific/public-engine checks and central no-fit policy checks passed; integration owner is updating the success fixture to a supported pair. Production behavior correctly rejected the unsupported request before fitting. This is not a remaining estimator or backend failure.
