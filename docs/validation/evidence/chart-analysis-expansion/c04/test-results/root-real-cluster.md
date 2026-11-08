# Root: actual cluster integration for C01–C04

Command (network-enabled execution):

```sh
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest backend/tests/cluster/test_chart_analysis_expansion.py -q --tb=short
```

**1 passed in 28.87 seconds**, no skips (latest rerun after the public model-scope correction). Earlier checkpoints passed in 36.67 seconds and 27.59 seconds after the constant-scaler fix and explicit OHLC role assertions. These reruns are one scenario, not three distinct tests. This is one end-to-end scenario with multiple assertions, not a sum of separately counted tests. Two JWT-authenticated API processes (18080/18081), separate interactive/batch workers and dispatchers, real PostgreSQL/RabbitMQ/S3, distinct service scratch directories. The existing disposable fixture was used and stopped its processes at teardown; only fresh UUID workspaces and synthetic data were created. No transport mocks.

Validated:

- Upload 10,000 complete synthetic CSV rows on API 1; read/await on API 2.
- Execute ECDF (full count, explicitly binned), mosaic (full contingency count), dumbbell (full paired count), OHLC (64-bar chronological display window, explicit native opening/closing role metadata and last-bar values).
- Execute full Fisher 2×2 counts/p=1 with explicitly unavailable conditional components at the support budget.
- Execute Gaussian mixture with two components; finite weights sum to one and the plot identifies standardized coordinates.
- Persist eight chart/analysis summary/analysis plot widgets, issue a real cross-workspace guest grant, read all four chart types and both analysis artifacts through the public endpoints.
- Native measurement range narrows shared ECDF to 1,000 observations.
- Hidden `private_note` filtering returns 422; raw dataset/run access and wrong-subject reads return 404; private identifiers/row values/parameters are absent from published artifacts.
- Fisher component-budget status and mixture cohort/component diagnostics survive both summary and plot projections. Public GMM output omits weights, original means/covariances, raw scaler center/scale and applied model parameters; the private authorized result still has its verified weights.
- Revocation invalidates access immediately.

This closes a representative real transport/ACL/storage/worker integration gap left by narrower C01–C04 unit tests. It does not cover all future cycle additions, all browser screens, production Kubernetes Pods, sustained concurrent-user load or a 100-million-row cluster workload. The final complete regression/cluster run remains a separate gate after C10.
