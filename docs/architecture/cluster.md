# Cluster architecture

English · [한국어](cluster.ko.md)

In cluster mode, separate Kubernetes Deployments run FastAPI, an outbox dispatcher, interactive Celery workers and batch Celery workers. The base Helm chart sets two replicas for each role at startup, including the API HPA minimum. Install PostgreSQL, RabbitMQ, S3-compatible storage and the OIDC identity provider and proxy separately. [Cluster installation](../install/02-cluster.md) · [Platform services](../install/03-platform.md)

```mermaid
flowchart LR
  Browser["Browser"] --> Proxy["OIDC proxy"]
  Proxy --> API["FastAPI"]
  API --> DB[("PostgreSQL · catalog, jobs and outbox")]
  API --> S3[("S3 · inputs, Parquet and file exports")]
  DB --> Dispatcher["Outbox dispatcher"]
  Dispatcher --> MQ["RabbitMQ"]
  MQ --> Interactive["Celery · prism.interactive"]
  MQ --> Batch["Celery · prism.batch"]
  Interactive --> DB
  Batch --> DB
  Interactive --> S3
  Batch --> S3
```

PostgreSQL is the source of truth for job status, dashboard revisions, ACLs and catalog data. RabbitMQ carries task messages on durable quorum queues. Celery ignores its own result backend and is configured for late acknowledgement, prefetch multiplier 1 and redelivery on worker loss. API and worker instances use independent ephemeral scratch. Ordinary data processing needs neither sticky sessions nor a shared filesystem. The optional arbitrary-Python Kubernetes executor uses a dedicated RWX volume for file transfer. [Queue configuration](../../backend/app/cluster/queue.py) · [Python executor](../install/reference/python-executor.md)

## Submission, delivery and recovery

1. The API captures dataset version pins. A new job and its outbox entry commit in the same PostgreSQL transaction before asynchronous acceptance. A file upload finishes staging the input in S3 before the job is created. A workspace-scoped `Idempotency-Key` reuses a submitted job for the same request. Reuse with a different payload returns HTTP 409.
2. A dispatcher commits an outbox reservation, publishes outside the transaction, then records delivery after broker confirmation. PostgreSQL notifications wake dispatchers when work is available. Each dispatcher uses a dedicated session for notifications. It polls again one second after each completed recovery iteration to cover missed notifications and delayed retries.
3. The worker claims the job atomically. An incrementing attempt number fences writes and completion. With the default 90-second lease the worker attempts renewal every five seconds. Recoverable jobs can run up to three attempts by default. Managed refreshes and version 2 agent prompt recommendations have separate retry rules. The dispatcher also republishes old queued jobs after a lost delivery.
4. Job completion and the publication of new dataset metadata commit together. Duplicate delivery may repeat computation and leave unreferenced objects, while fenced publication prevents an old attempt from overwriting the current result. Reference-aware garbage collection removes eligible objects. [Job repository](../../backend/app/cluster/repository.py) · [Dispatcher](../../backend/app/cluster/dispatcher.py) · [Retention and reporting](../operations/retention-reporting.md)

Charts, chart previews and table queries use `prism.interactive`. Other jobs, including imports, distributions, joins, analysis, preparation and file exports, use `prism.batch`. Metadata, authorization and job polling may be served directly by the API. The ordinary hard task limits are 120 seconds for interactive work and 3,600 seconds for batch work. Streaming AI tasks use separate timeout handling. Default admission allows 20 queued or running jobs per workspace, 1,000 globally and 10 per actor in a workspace. Each workspace starts with one concurrent execution slot and eight execution credits per lane. Credits meter operations and are independent of actual memory limits. [Queue routing and admission](../../backend/app/cluster/repository.py) · [Scheduling](../../backend/app/cluster/scheduling.py)

## Identity and data access

- A trusted OIDC proxy establishes the browser session and forwards a bearer JWT to the API. The API accepts RS256 and ES256, validates issuer, audience, expiration and subject, and verifies the selected workspace against signed membership claims. When the primary workspace claim is absent, the subject is the default workspace. The proxy is responsible for login, logout and CSRF protection. For authenticated API requests the service sets `Cache-Control: no-store` and checks the supplied Origin on mutation requests. [Authentication and ingress](../install/03-platform.md#authentication-and-ingress) · [Authentication middleware](../../backend/app/cluster/auth.py)
- The workspace is the default dataset access boundary. Prism applies active-account, role and feature-specific resource checks. Workers and job readback recheck relevant access. Dashboards have their own ACLs and revision checks. Authenticated external recipients receive a grant-scoped dashboard view with a restricted field projection. Dataset authorization is workspace-level, with no per-dataset row-level security. [Accounts and roles](../product/accounts.md) · [Sharing architecture](../../backend/app/cluster/shared_boards.py)
- A private bucket stores objects under workspace-hashed prefixes. API endpoints authorize access before issuing a five-minute signed URL for a completed file export. The URL works as a bearer credential until it expires. Optional direct upload uses server-created multipart sessions and signed part URLs. Completion verifies session ownership, parts and object size. [Object storage](../../backend/app/cluster/blobs.py) · [Direct upload](../../backend/app/cluster/uploads.py)

## Parquet range reads and disk staging

Polars and DuckDB read byte ranges from pinned S3 Parquet objects for queries and profiling. Requests carry an ETag condition and the version ID when available. Prism verifies the response range, length and identity. Polars projects relevant columns into Arrow record batches and evaluates Polars filters. DuckDB uses an opaque, read-only handle valid in the current execution scope. The default block cache is 64 MiB per process with 1 MiB blocks. These limits cover cached blocks. Decoded batches, engine memory and spill have separate budgets.

Whole-file operations such as upload conversion and inbox import may stage files on local disk. The staging cache defaults to 8 GiB. Uploads, intermediate files, spill and exports can use additional scratch. The Helm defaults give each worker Pod a 24 GiB scratch cap. Cluster inbox import accepts a single file under its workspace prefix. Local catalogs and dashboards need a separate migration or re-registration when moving to a cluster. [Range reader](../../backend/app/cluster/ranged.py) · [Storage and workload sizing](../install/reference/cluster-capacity.md)

## Deployment and evidence

A Helm migration Job applies the PostgreSQL migration ledger before installation or upgrade. API readiness checks the database schema and S3 so an available API can accept work into the outbox during a broker outage. Dispatcher probes measure loop progress. The default API HPA spans 2–10 replicas. Separate worker pools can use optional KEDA with 2–12 replicas per pool under the base chart settings. A 2 CPU, 4 GiB worker Pod starts with one Celery child and two Polars threads. Each task runs entirely in one child, so more Pods raise concurrency without enlarging a single job's memory budget. [Helm defaults](../../deploy/helm/prism/values.yaml) · [Operations](../install/06-operations.md)

The opt-in tests exercise multi-process behavior against PostgreSQL, RabbitMQ and S3-compatible storage. Kubernetes placement, node drain, proxy and storage connectivity, broker quorum recovery and workload latency require acceptance in the deployment environment. Historical scale measurements document their dataset shape, concurrency and memory scope. [Cluster tests](https://github.com/Shuhimer/Prism/tree/master/backend/tests/cluster) · [Operational acceptance](../install/06-operations.md) · [Scale measurements](https://github.com/Shuhimer/Prism/blob/master/docs/validation/scale.md) · [Earlier cluster review](https://github.com/Shuhimer/Prism/blob/168065440f25eb8834d6b195424d143385e658b7/docs/architecture/cluster.md)
