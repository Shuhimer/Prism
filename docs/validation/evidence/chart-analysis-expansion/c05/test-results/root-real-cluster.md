# Root C05 actual cluster checkpoint

```sh
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest backend/tests/cluster/test_chart_analysis_expansion.py -q --tb=short
```

**1 passed in 37.55s**. This extends the same representative scenario from C04; it is one test, not another independent test for every widget.

Real PostgreSQL, RabbitMQ, S3, two JWT API processes and separate workers/dispatchers process 10,000 synthetic observations. Five new chart types, Fisher, Gaussian mixture and KS produce eleven persisted widgets across summary/plot views. Cross-workspace guest publication, original-measure filtering, hidden-source denial, wrong-subject denial and grant revocation all pass. Private source/model arrays remain excluded from public responses.

Bland–Altman retains all10,000 pairs in its moments while displaying100 points and marks derived-axis brushing unavailable. KS retains5,000 observations per ordered group, its requested/applied p calculation and complete safe status receipt across storage and guest views.

The first invocation failed a root test assumption that requesting exact KS must always yield exact arithmetic. SciPy legitimately used asymptotic fallback for this nearly equal-CDF fixture. The corrected assertion requires the exact request, an allowed applied method and a nonempty fallback explanation whenever it changes. Scientific fallback/underflow tests separately verify the numerical behavior; product logic was not changed to hide this result.

This is actual process/service-boundary acceptance, not a Kubernetes deployment, external model call or concurrent-load SLA.
