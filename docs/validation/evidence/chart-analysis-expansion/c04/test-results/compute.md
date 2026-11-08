# C04 central integration — frozen

Implemented only after all 25 actual D01–D05 responses and C03 UI/fixture gates passed.

Gaussian mixture uses the existing numeric service, outside the categorical aggregate registry. Added separate h.mixture_components(1–8), covariance_type(4 families), reg_covar, gmm_n_init(default1), mixture_tol, with existing max_iter/seed. Existing global k≥2 and KMeans starts10 are unchanged. Pure gaussian_mixture_policy.py supplies options/validation and a 100M structural proxy, at most10k complete fitting rows and10features. Full/tied use D²; diagonal/spherical use D. This is a work budget, not a wall-time SLA.

SQL and dataframe adaptive paths choose complete rows before bounded allocation. Auto/sample use the actual settings budget; exact counts eligible rows and rejects over-budget fitting before fetchdf. Stale target/group/order fields do not enter GMM's projection or completeness definition. Persistence/tuning/scenarios are rejected, including before the global saved-scenario shortcut. Preflight never fits, permits a regularized constant one-component baseline with warning, checks distinct Float64 model coordinates, and returns matching exact/auto selection receipts and resource budget. Original42 numeric gates and C01–C03 categorical contracts remain separate.

Candlestick is registered with typed time, supplied open/close/low/high role reuse, raw-only/single-series validation and 5,000 default/20,000 maximum latest-valid display window. Catalog exposes roles and disables time buckets. Shared selections permit time ranges only. The valid broad chart helper and raw-only time-role fixture were updated; scientific OHLC module/tests remain visual-owned.

## Validation

All HTTP tests used the explicit network grant required by this environment.

- All38 chart API kinds/time contracts: **80 passed**,20.80s.
- New central GMM7 tests plus broad Gaussian-mixture valid/invalid/API-board9 cases: **16 passed**,6.12s.
- C04 central plus C01/C02/C03 contracts/catalog/recommendation/adaptive regression: **151 passed**,20.74s.
- Final C04 central file including high-precision-coordinate-collapse guard: **8 passed**,6.43s.
- compileall and git diff --check passed.

Meaningful new gates include the full covariance300-row→41-row settings budget; strict exact rejection before training; preflight forbidden from fitting; K1/constant5-row baseline; stale unrelated missing columns ignored; SQL/frame likelihood parity on identical complete coordinates; public scenario shortcut/persist/tune rejection; 120,000-row SQL source projected to10k auto rows or only3 valid exact rows with a pre-fetch frame-size/column spy; Decimal levels collapsing into one Float64 coordinate rejected before multi-component fitting.

## Cost observations

compute-gmm-cost-probe.json records actual temporary sklearn estimator probes: standardized/seed42/threadpool1; diagonal/spherical N10k/D10/K8 and full/tied N1250, plus a collinear stress case. Fit elapsed ranged .063–.236s in those early-converging cases; absolute RSS includes interpreter/imports/generated arrays. The high configured-proxy stress case converged early and is explicitly not a worst-case guarantee. These are not service SLA or 100M-row validations.

Owned sources: app/{analysis,charts,sql_analysis}.py; analytics/{schema,gaussian_mixture_policy,scope,catalog,parameters,feature_policy,estimators,service,adaptive,preflight,feature_candidates}.py; visualization/{contracts,service}.py. Owned tests: support/{analysis,charts}.py, dashboard/test_chart_catalog.py, new analytics/test_expansion_c04_contract.py. Scientific modules remain inference/visual-owned. No commits/staging or protected user files changed.
