# Cluster sizing and workload placement

English · [한국어](cluster-capacity.ko.md)

[Installation guide](../README.md) · [Operational checks](../06-operations.md)

Plan nodes, storage and workers around your data and concurrent jobs. Use the examples as starting budgets for representative load tests.

## Capacity planning

Measure column count, string sizes, join cardinality and concurrent jobs alongside row count. These are initial budgets, not performance guarantees.

| Workload | Starting point |
| --- | --- |
| Local checks | 4 CPUs, 8–16 GiB RAM, at least 20 GiB free SSD for functional testing |
| Initial production app nodes | Three nodes with 8 vCPUs and 32 GiB RAM each, assuming managed DB, queue and S3 |
| PostgreSQL | Start measuring at 4 vCPUs, 16 GiB RAM and 100–200 GiB SSD |
| RabbitMQ | For HA, three nodes starting at 2 vCPUs and 4 GiB RAM each |
| S3 | Budget for data, old versions, results and backups. Start estimating around 1 TiB. |
| Dedicated large-batch node | Example 32 vCPUs and 128 GiB RAM, with 8–16 CPUs and 32–64 GiB per worker |
| Worker scratch | Default 24 GiB. Large batches may need 200–500 GiB or more based on measurement. |

Adding Pods increases concurrency. One Polars job uses memory within one Pod. Parquet uses object range reads and per-process RAM caching. Imports, conversions and spill can still use full files on local disk. Budget range cache, staging cache, scratch, RAM and node disk together. Size 100-million-row workloads independently of chart defaults.

## Deployment resource budget

[cluster-values.yaml](../examples/cluster-values.yaml) starts with eight application Pods and autoscaling disabled. The API PDB defaults to `maxUnavailable: 1`. Worker/dispatcher PDBs and per-role topology spread are optional, enabled in the production example and disabled in the base chart. Define anti-affinity and general app NetworkPolicies separately. Validate node/AZ recovery with actual placement and capacity.

| Component | Count | CPU request / limit per Pod | RAM request / limit per Pod | Ephemeral request / limit per Pod | Scratch emptyDir cap |
| --- | ---: | --- | --- | --- | --- |
| API | 2 | 250m / 2 | 512Mi / 2Gi | 1Gi / 8Gi | 8Gi |
| interactive worker | 2 | 1 / 2 | 2Gi / 4Gi | 10Gi / 24Gi | 24Gi |
| batch worker | 2 | 1 / 2 | 2Gi / 4Gi | 10Gi / 24Gi | 24Gi |
| Dispatcher | 2 | 100m / 1 | 128Mi / 512Mi | Unspecified / unspecified | 1Gi |
| Total for 8 running Pods | 8 | **4.7 / 14 CPUs** | **9.25 / 21Gi** | **42 / 112Gi for explicitly configured values** | **114Gi** |

Scratch caps do not reserve disk. Allow for logs, layers, JDBC JARs and node system reservations. Dispatcher ephemeral storage is unspecified, so 112Gi is not a total enforced ceiling. Each Deployment rolls out with `maxSurge: 1` and `maxUnavailable: 0`. Allow up to four additional Pods and recalculate using maximum replica counts when autoscaling.

Budget temporary and optional resources separately:

- migration Job: CPU 100m/1, RAM 128Mi/256Mi(request/limit). maintenance Job: CPU 100m/1, RAM 256Mi/1Gi, scratch cap 1Gi.
- Each arbitrary-Python Job adds two containers totaling 300m requested CPU / 3 CPU limit and 288Mi requested RAM / 2176Mi default limit (`2Gi + 128Mi`). Recalculate if `pythonPreparation.memory` changes. Include memory emptyDirs for `/tmp` (256Mi) and output (maximum + 1Mi). Multiply by concurrent Jobs and include their existing batch workers.
- [platform.yaml](../examples/platform.yaml) adds three PostgreSQL and three RabbitMQ instances totaling 6 requested/18 limited CPUs, 12/36Gi RAM and 360Gi PVCs (3×100Gi + 3×20Gi). Budget operators, S3, Ingress, OIDC and monitoring separately. The [SeaweedFS evaluation](../examples/seaweed-values.yaml) specifies 112Gi data PVCs. Render the external chart to inspect additional defaults.

Match feature limits to node headroom. The example starts at 1 GiB upload (`runtime.maxUploadBytes: 1073741824`). Before raising to the app default of 5 GiB, account for concurrent files and spill. `runtime.cacheBytes: 2147483648` budgets 2 GiB for whole-object staging only. Range cache, query memory, spill and upload/export files are separate. CSV, Excel and connector staging can store whole objects. `PRISM_RANGE_BLOCK_BYTES` (1 MiB), `PRISM_RANGE_CACHE_BYTES` (64 MiB) and `PRISM_SOURCE_SCHEDULE_SECONDS` (5 seconds) have no dedicated chart value. Set them through `runtime.existingSecret` if needed. The minimum effective range cache holds one block. Investigate both worker memory and spill space for an oversized job.

<a id="워커-병렬-처리"></a>

## Worker parallelism

At startup Helm workers calculate Celery prefork processes from container CPU and memory. Independent jobs can run in separate children. Each child uses its assigned Polars threads for Parquet scans and aggregation. Defaults give **one process × two threads** for **2 CPUs/4 GiB**, or **four processes × two threads** for **8 CPUs/16 GiB**. A single job runs in one child. Workspace admission limits and queue depth also affect throughput.

| Goal | Per-worker Helm settings |
| --- | --- |
| Serve concurrent short queries | `workers.interactive.maxProcesses` caps processes. Default 4. |
| Favor a single large batch | `workers.batch.maxProcesses: 1` |
| Give each concurrent job more memory | Increase `workers.batch.processMemoryMiB` or `workers.interactive.processMemoryMiB` according to measured RSS. Default 3072. |

Workers reserve space for the parent and choose a process count that fits both CPU and memory. The per-process figure estimates concurrency. A job may exceed it. A child over its RSS budget is recycled **after the job finishes**. Kubernetes enforces the container memory limit. DuckDB's default query memory setting is 256MB per session. Measure representative RSS, scratch and waits before increasing concurrency or replicas.

## Node placement, drain and dispatcher progress

Enable `workers.interactive.podDisruptionBudget`, `workers.batch.podDisruptionBudget` and `dispatcher.podDisruptionBudget` with `{enabled: true, maxUnavailable: 1}`. This avoids permanently blocking voluntary drain of a single replica, but permits its temporary absence. For continuity provision at least two replicas and spare node capacity. PDBs do not cover involuntary failure or guarantee availability during Deployment rollouts.

`scheduling.topologySpread.enabled: true` prefers spreading Pods per release/role across `kubernetes.io/hostname` with `maxSkew: 1` and `ScheduleAnyway`. Use `topology.kubernetes.io/zone` after verifying labels. With `DoNotSchedule`, insufficient eligible nodes/zones can leave Pods Pending. Test hard constraints in your cluster.

The default worker `terminationGracePeriodSeconds` is `runtime.taskTimeLimit + 60`; dispatchers get 60 seconds. Overrides below actual job, idle AI or Python cleanup times can interrupt warm shutdown. Jobs exceeding the grace period require lease recovery and idempotent execution. During a drain, verify that new work stops and running jobs finish or recover without duplicate results.

`dispatcher.probes.enabled` defaults to true. Startup/readiness use `app.cluster.dispatcher_health` to check the timestamp of the last completed iteration. Dependency errors can be retried while the process remains live. A stalled loop fails readiness. `livenessEnabled` defaults to false. Measure the longest healthy iteration before enabling it and setting `livenessMaxAgeSeconds` (default 300). Monitor source refresh and outbox success separately. Startup probes run every 5 seconds for 60 attempts; enabled liveness probes restart after three failures 30 seconds apart.

## Network and storage

| Source | Destination | Purpose |
| --- | --- | --- |
| Users | HTTPS Ingress/proxy 443 | Web, API and sign-in |
| Authentication proxy | API Service 80, IdP 443 | Forward authenticated requests |
| API/workers/dispatcher | PostgreSQL 5432, RabbitMQ 5671/5672, S3 HTTPS | Metadata, jobs and files. Grant least privilege per component. |
| API/workers | IdP JWKS, optional model API and sources | Validate tokens and use integrations |
| Report workers | SMTP 587/465 | Scheduled delivery |
| Batch workers | Kubernetes API | Python Jobs only |

Allow DNS, certificate renewal and registry pulls. Keep RabbitMQ management 15672, databases and S3 administration private. Install private CAs in OS/driver trust stores and preserve TLS verification. The chart does not automatically consume arbitrary `extraVolumes` or `extraEnv`. Mount private CAs, ADC files and SFTP known_hosts via an explicit chart extension or reviewed post-render/Kustomize patch.

Images run non-root as **10001:10001** with a read-only root. A scratch init container creates `/scratch/tmp` in an emptyDir. Pod `fsGroup` is 10001. Verify permissions and CSI fsGroup behavior for any additional PVC/bind mounts. Regular API/workers use S3 and ephemeral caches. Only the arbitrary-Python Kubernetes executor requires a dedicated RWX PVC. Worker emptyDirs can disappear on restart.

## Before scaling

The chart enables API HPA by default, while the example `cluster-values.yaml` disables HPA, Ingress and maintenance. Enable `api.hpa.enabled: true` after provisioning Metrics Server. Enable `keda.enabled: true` after installing KEDA for worker autoscaling. Use one replica controller per workload. Plan `runtime.workspaceRunningInteractive`, `workspaceRunningBatch`, `maxWorkspaceJobs`, `maxGlobalJobs` and DB connections together.

The eight default replicas (2 API, 4 workers, 2 dispatcher) request about **4.7 CPUs, 9.25 GiB RAM and 42 GiB ephemeral storage**. Budget infrastructure, system Pods, migrations and surge separately. Default `runtime.cacheBytes` is 8 GiB and worker scratch is 24 GiB. Parquet larger than the whole-object cache can be read using S3 ranges. Upload, conversion, import and materialization still require local staging/spill. Size the largest single job before scaling Pod count. `PRISM_DB_POOL_SIZE` is per process. Include worker children, migrations and monitoring in the connection budget.

Budget one additional PostgreSQL connection per dispatcher replica for job wakeups. Use a direct or session-pooled connection to receive notifications when a ready job is submitted or an execution slot opens. Dispatchers also poll the durable outbox on a one-second interval to recover missed notifications and pick up delayed retries.

Complete [operational acceptance](../06-operations.md). Plan re-registration or a separate migration from local SQLite. The cluster installer does not migrate it automatically.
