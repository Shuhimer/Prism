# Deployment health and monitoring

English · [한국어](cluster-monitoring.ko.md)

[Installation guide](../README.md) · [Operational acceptance](../06-operations.md)

Check all four Deployments after installation. Monitor both queue and scheduler progress in service.

## Verify the deployment

Run these commands in your target namespace. Examples use release `analytics` and namespace `prism`.

```bash
helm status analytics -n prism
kubectl -n prism get deployment,pod,service,job,cronjob
kubectl -n prism rollout status deployment/analytics-prism-api --timeout=5m
kubectl -n prism rollout status deployment/analytics-prism-worker-interactive --timeout=5m
kubectl -n prism rollout status deployment/analytics-prism-worker-batch --timeout=5m
kubectl -n prism rollout status deployment/analytics-prism-dispatcher --timeout=5m
```

Database readiness checks every migration in `app.cluster.db.migration_registry()`. In the same environment run `python -c "from app.cluster.db import migration_status; print(migration_status())"` for missing entries. Register each new migration once. A partial set of historical markers is insufficient.

The migration hook runs on `pre-install,pre-upgrade` with weight -5, before the ConfigMap and Deployments. Only the runtime Secret supplies its environment. It has a 300-second limit and `backoffLimit: 3`. Successful Jobs are deleted, so their absence after installation is expected. On failure inspect the remaining Job and logs. Remove secrets before sharing logs.

```bash
kubectl -n prism describe job analytics-prism-migrate
kubectl -n prism logs job/analytics-prism-migrate --all-containers=true
```

| Signal | Scope and limits |
| --- | --- |
| API startup/liveness `/api/health` | Process responds. Check DB, S3, RabbitMQ and workers separately. |
| API readiness `/api/ready` | All required registered migrations, base schema and S3 bucket access. Partial migrations fail. Verify broker and job completion separately. |
| Worker startup/readiness | Looks for `.worker-ready`, written after the Celery consumer starts. It does not continuously test broker connectivity. |
| Dispatcher startup/readiness | Reads local heartbeat from the last completed main loop (maximum age 120 seconds by default). Retries can advance despite DB/broker errors. Monitor outbox progress. Liveness defaults off. |
| Maintenance | Enabling the CronJob invokes `--apply` to perform actual deletion. Leave off until acceptance. |

The Service is `analytics-prism:80`. Run `kubectl -n prism port-forward service/analytics-prism 8000:80`, then use `curl --fail http://127.0.0.1:8000/api/health` and `curl --fail http://127.0.0.1:8000/api/ready` in another terminal. For final acceptance, sign in through external HTTPS/OIDC and complete an upload, query/chart and export.

## Install monitoring

Reuse your existing observability platform, or deploy Prometheus/Grafana, for example:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version 92.17.1 -n monitoring --create-namespace \
  -f /secure/path/monitoring-values.yaml --wait --timeout 10m
```

In `monitoring-values.yaml`, use upstream values for the selected chart version to configure persistent PVCs, size and retention, admin Secret, auth proxy and Alertmanager receivers. Configure persistent storage for long-term monitoring. Configure Grafana access and notification recipients separately.

The Prism metrics CLI prints **Prometheus text format**:

```bash
PYTHONPATH=backend .venv/bin/python -m app.cluster.metrics --prometheus
```

Collect output using a management host's node_exporter textfile collector or a separate authenticated exporter. Write to a temporary file in the actual collector directory, replace atomically and monitor failures. Example:

```bash
set -e
PYTHONPATH=backend .venv/bin/python -m app.cluster.metrics --prometheus \
  > /var/lib/node_exporter/textfile_collector/prism.prom.tmp
mv /var/lib/node_exporter/textfile_collector/prism.prom.tmp \
  /var/lib/node_exporter/textfile_collector/prism.prom
```

Grant the command account database access and collector-directory write permission. Run every minute via timer/cron and alert on stale files. Deploy this adapter separately. `/api/cluster/metrics` is an authenticated workspace-scoped API.

Alert on oldest queued/outbox age, expired leases, failure rates, DB connections and latency, RabbitMQ memory/disk, S3 errors, worker OOM, scratch usage, failed schedules and missing backups. Collect stdout with your existing Fluent Bit/OTel/Loki pipeline. Exclude tokens, DSNs and request bodies. Configure application audit retention and log platform retention separately.

## Scheduler progress and short GC transactions

The PostgreSQL migrations in the current image create `prism_component_progress`. Upgrade API, workers and dispatcher together. No additional service is required.

The operator-only global metrics CLI exposes `source_scheduler_success_age_seconds`, `source_scheduler_stale` and `source_scheduler_stalled_replicas`. Workspace user status omits global progress. The default alert threshold for time since success is 60 seconds. Set `PRISM_ALERT_SOURCE_SCHEDULER_SECONDS` in both dispatcher and metrics environments to change it. Inspect stalled replicas even if another is healthy. Dispatcher process liveness alone cannot confirm source scheduler progress.

For each object, GC reacquires the adoption lock and checks current references, active workspace and ETag/version. Object-store calls use 1-second connect/read timeouts and zero retries. Per-object DB scans have a short budget and may defer or time out for large catalogs. Monitor `deferred` and `max_lock_seconds`. Object listing still has a cost and no strict five-second SLA applies. Preserve dry-run, grace, backup and acceptance procedures. [Implementation verification](https://github.com/Shuhimer/prism/blob/master/docs/validation/service-improvements-d854190.md)
