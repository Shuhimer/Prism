# Operational acceptance and troubleshooting

English · [한국어](06-operations.ko.md)

[Installation guide](README.md) · [Operations guide](../operations/README.md)

Verify sign-in, processing, persistence and recovery in the target environment before opening the team service.

| Operational task | Reference |
| --- | --- |
| Size nodes and storage | [Resource budgets and placement](reference/cluster-capacity.md) |
| Check migrations, Pods and job metrics | [Deployment and monitoring](reference/cluster-monitoring.md) |
| Validate Python network isolation | [Executor and CNI acceptance](reference/python-executor.md#verify-cni-enforcement-before-enabling-untrusted-code) |
| Upgrade, restore backups and apply retention | [Recovery and upgrades](reference/upgrade-recovery.md) |

<a id="노드-분산draindispatcher-진행-감시"></a>

For node drain or dispatcher readiness, check [Pod distribution and heartbeat](reference/cluster-capacity.md#node-placement-drain-and-dispatcher-progress).

## Acceptance checks

Record results by domain, account, source and provider. Start small, then test a representative load.

| Check | Acceptance criterion |
| --- | --- |
| Health | `/api/health` and `/api/ready` healthy. API, workers, dispatcher and migrations healthy. |
| Authentication | Invalid JWT rejected, workspaces isolated, bootstrap administrator and member roles correct |
| Persistence | Upload a file and save a chart and dashboard. Restart the API/workers and reopen them. |
| Connectors | Test authentication, allowlist, small import, types, timeout and denial on each target source. |
| Job recovery | Terminate a test worker. Confirm lease recovery, single publication and outbox drain. |
| SQL schedules | Build status visible, previous version preserved on failure, chart updated on success |
| Optional Python | Job executes with RWX access, timeout, network isolation and output limits. |
| Optional AI | Verify text tool calls against an actual provider, permission rechecks and cost/call controls. |
| Optional email | Check capture, delivery, time zone and history for an approved test recipient. |
| Recovery | Restore to a separate DB/bucket and verify representative data, boards and encrypted credentials. |
| Load | Measure p95, memory, scratch and queue waits using representative widths, joins, groups and user concurrency. |

From an administration host, securely load production Secrets and values corresponding to chart ConfigMaps such as `PRISM_PUBLIC_ORIGIN`, `PRISM_JWT_ISSUER`, `PRISM_JWT_AUDIENCE`, `PRISM_JWKS_URL`, `PRISM_S3_BUCKET`, `PRISM_S3_ENDPOINT` and `AWS_DEFAULT_REGION`, then run:

```bash
PYTHONPATH=backend .venv/bin/python tools/production_preflight.py
PYTHONPATH=backend .venv/bin/python tools/production_preflight.py --live
```

Offline preflight validates configuration and leaves network checks `blocked`. Live preflight checks read access and required properties for real DB/JWKS/S3 endpoints. It requires PostgreSQL `sslmode=verify-full`, an `amqps` broker and HTTPS endpoints. Its broker check verifies the scheme only. Test AMQP login, publish and consume separately. Keep credentials and Secret YAML out of support tickets. Validate security, performance and actual drivers in your environment.

## Troubleshooting by symptom

| Symptom | First checks |
| --- | --- |
| Sign-in loop or 401 | Issuer/audience, forwarding ID/access tokens, workspace claim, proxy cookie domain/Secure and clock |
| Migration failed | Secret existence, DB URL/DNS/TLS/permissions, image pull and hook Job logs |
| Upload gets 413 or stops | App limit, Ingress body limit/timeout, direct upload CORS/public endpoint and disk |
| Jobs remain queued | Dispatcher, outbox, RabbitMQ vhost/permissions, worker queue name and workspace admission |
| 507, OOMKilled or Evicted | Whole-object cacheBytes, separate range cache, worker memory/spill/scratch, node ephemeral capacity and single-job size |
| Python Pod Pending | RWX StorageClass/PVC, UID permissions, image pull, RuntimeClass and quota |
| Python external requests fail | Default network isolation. Include dependencies in the executor image. |
| External connections missing | Current workspace, enabled registrations/allowed destinations in Settings → Data connections, common connector key for API/workers and completed rollout |
| SFTP denied | Host fingerprint, known_hosts mount, account and allowed roots |
| AI/SMTP decryption fails | Identical Fernet key across Pods, original key at restore and any rotation |
| Report failed | Chromium path, fonts, worker resources, SMTP TLS/authentication, asset permissions and stored images |
| HPA unknown or KEDA failure | Metrics Server, KEDA CRDs/operator, broker access and scaler permissions |
