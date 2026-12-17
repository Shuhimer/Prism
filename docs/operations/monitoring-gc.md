# Monitoring and storage cleanup

English · [한국어](monitoring-gc.ko.md)

## Workspace status and operator metrics

An active cluster workspace member can call `GET /api/operations`. It reports job counts, age of the oldest queued job and undelivered outbox entry, expired leases, recent failures, and threshold warnings for that member's signed workspace. The workspace administrator can also see execution capacity in Settings → Operations status. Capacity uses operation credits for interactive and batch workloads. Pod limits and measured memory usage govern actual resource capacity.

Operators can collect global counts and local disk usage from the CLI. Publish a textfile by writing a temporary file and renaming it atomically. Alert on collection errors and stale file updates.

```bash
python -m app.cluster.metrics
python -m app.cluster.metrics --prometheus
```

The optional Helm listener serves global queue, scheduler and agent gauges on HTTPS port 9464. It uses a dedicated ClusterIP, a NetworkPolicy restricted to the monitoring pods, and bearer authentication. The public ingress serves the API service, which has no metrics endpoint. The listener reports shared database state and omits its own pod disk. Collect disk usage for the relevant API and worker volumes through infrastructure monitoring or the CLI.

1. Create `metrics.databaseSecret` with `PRISM_DATABASE_URL` for a role with read access to `prism_jobs`, `prism_outbox`, `prism_agent_runs`, and `prism_component_progress`.
2. Create `metrics.tokenSecret` with key `token` and an ASCII bearer token of at least 32 characters with no whitespace. Create `metrics.tlsSecret` with `tls.crt` and `tls.key`. Set `metrics.serviceMonitor.caSecret` to a separate Secret containing the scraper's `ca.crt`. The certificate must cover `<release>-prism-metrics.<namespace>.svc`. Restart the listener after rotating its token or certificate.
3. Enable `metrics.enabled` and set `metrics.prometheusNamespace` and `metrics.prometheusPodLabels` for the scraper. Confirm the cluster's CNI enforces NetworkPolicy.
4. Enable `metrics.serviceMonitor.enabled` and `metrics.rules.enabled` after installing the corresponding Prometheus Operator CRDs. Set their labels and configure Prometheus to select them from the Prism namespace. Scraping with a separately configured collector also works with the ServiceMonitor disabled. Set the `prism_cluster` target label to `<namespace>/<release>` when using the supplied rules or dashboard.
5. Enable `metrics.dashboard.enabled` for the Grafana provisioning ConfigMap, or import its dashboard JSON into Grafana. Set the Prometheus data source. Confirm an authorized scrape succeeds, a missing token returns 401, and the public URL for `/metrics` returns 404.

The chart uses one exporter replica. Queries use `max` by release and, for job states, by status. Multiple scrapers observing the same database therefore do not add duplicate counts. Job and retained agent-run status labels have bounded values. Retained call and reserved-token gauges may fall when old runs are removed and represent workload, independent of billing. The active agent update age excludes paused runs and runs awaiting user input or review.

| Signal | Default threshold | First check |
| --- | --- | --- |
| Oldest queued job | 300 seconds | Worker capacity and broker connectivity |
| Oldest undelivered outbox record | 60 seconds | Dispatcher and broker connectivity |
| Expired leases | 1 | Worker and database connectivity |
| Failed jobs in the last hour | 5 | Worker and job logs |
| Local disk utilization | 85% | Cache, spill and stale job directories |

The chart rules also warn on stale source scheduler progress and after two minutes without a fresh successful scrape. A scrape older than 90 seconds is stale. Tune the queue, outbox, leases and failed-job rules under `metrics.rules`. For the CLI and workspace warnings, use `PRISM_ALERT_QUEUE_SECONDS`, `PRISM_ALERT_OUTBOX_SECONDS`, `PRISM_ALERT_EXPIRED_LEASES`, `PRISM_ALERT_FAILED_JOBS`, and `PRISM_ALERT_DISK_RATIO` where applicable. These are initial operating thresholds. Disable the ServiceMonitor and rules individually or set `metrics.enabled=false` to remove the listener and all its resources. [Response-time measurement](response-time.md)

## Object cleanup and retention

Start with a dry run. The workspace filter applies to object collection. Outbox retention is global and defaults to seven days.

```bash
python -m app.cluster.maintenance --workspace team-id
python -m app.cluster.maintenance --workspace team-id --apply --grace-hours 24 --limit 100
```

Collection considers current, aged objects from managed workspace categories. It protects referenced objects and skips workspaces with queued or running jobs or open uploads. Apply rechecks references, ETags and ages under a write lock. Use small batches during a maintenance window and keep the JSON report. Manage S3 object versions, delete markers and incomplete multipart uploads through provider lifecycle rules. Keep operator-owned `inbox/` originals under a separate retention policy.

Trash and completed job cleanup scans bounded batches with workspace cursors. The next run continues past records that are currently protected, and the cursor cycles to revisit assets that can become eligible later. Dry runs preserve the cursor. [Retention and scheduled reports](retention-reporting.md)
