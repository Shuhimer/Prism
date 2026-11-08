# Root C07 actual cluster checkpoint

```sh
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest backend/tests/cluster/test_chart_analysis_expansion.py -q --tb=short
```

Actual result: **1 passed in43.07s**. Same representative scenario extended through C07, not seventeen separate tests.

Real PostgreSQL/RabbitMQ/S3, two JWT API processes and separate workers/dispatchers process10,000 observations and persist17 widgets. Seven new charts and five new analysis types preserve actual guest publication, native cross-filters, selected artifacts, hidden-source/model privacy, wrong-subject denial and revocation checks.

ACF analyzes the last4,096 contiguous regular observations and returns11 lag rows without emitting invented raw-row selection predicates. Seasonal decomposition uses the same bounded contiguous-window size, period16, explicit source/selected counts and16 unsupported edge trend/residual observations. Saved summary/plot guest views preserve these statuses and keep private source IDs/parameters absent.

Prior C04–C06 passes are earlier revisions of this one scenario and must not be added as distinct tests. No claim of production Kubernetes, external model-server,100M-row or concurrent-load validation is made.
