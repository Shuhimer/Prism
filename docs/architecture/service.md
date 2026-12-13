# Prism service architecture

English · [한국어](service.ko.md)

| Component | Responsibility |
| --- | --- |
| React and TypeScript | Serve the home, workspace and report views. Render charts, virtualized tables and dashboard interactions from API responses. |
| FastAPI | Assemble routes, authorize requests, read the catalog and serve metadata or synchronous results. Submit eligible operations as background jobs. |
| Execution layer | Pin dataset versions, apply filters and select the engine for each operation. Polars is the default. DuckDB handles selected SQL, extended charts and operations that can spill to disk. |
| Persistence | In local mode, SQLite and local files hold durable state. In cluster mode, PostgreSQL holds the catalog, access rules, revisions, jobs, outbox and small results. S3-compatible storage holds immutable Parquet versions, uploaded inputs and file exports. |

## Deployment modes

**Local** (`DATA_VIZ_MODE=local`) runs a single API process with a bounded, in-process thread queue. Workspaces use local catalogs and files under the same service identity, which browsers connected to that instance share. A restart can interrupt local jobs. Multiple API processes do not share the in-memory queue. [Local installation](../install/01-local.md)

**Cluster** (`DATA_VIZ_MODE=cluster`) separates the API, dispatcher and Celery worker pools. Instances share PostgreSQL and object storage and use their own temporary disk. The dispatcher publishes job IDs from the PostgreSQL outbox to RabbitMQ. Workers claim jobs and update their state in PostgreSQL. Additional worker processes increase concurrency. Each job is computed within one worker process, using its own threads and memory. [Cluster architecture](cluster.md)

## Query and result boundaries

The browser requests chart aggregates, selected points or table pages. The frontend uses separate request lanes for visualization, auxiliary work and metadata, with up to four, two and four concurrent requests respectively. Those limits are per browser client. The backend still enforces admission and resource limits independently.

A bounded response can require a full filtered scan, grouping or sort. Chart and analysis results record the engine and relevant input scope, including sample or approximation details where the operation uses them. The render limit for full scatter and bubble displays defaults to 200,000 points. The server rejects a full-mode request over that limit. [Result contracts](../product/result-contracts.md) · [Capacity planning](../install/reference/cluster-capacity.md)

## Implementation boundaries

| Area | Source |
| --- | --- |
| HTTP assembly and lifespan | [`main.py`](../../backend/app/main.py) and [`bootstrap/`](../../backend/app/bootstrap/) |
| Workspace routes and state | [`main.tsx`](../../frontend/src/main.tsx) and [`WorkspaceApp.tsx`](../../frontend/src/WorkspaceApp.tsx) |
| Service logic shared by API and workers | [Dataset services](../../backend/app/features/datasets/), [dashboard services](../../backend/app/features/dashboards/) and [visualization](../../backend/app/features/visualization/) |
| Engine policy and snapshot access | [`execution.py`](../../backend/app/execution.py) and [`storage.py`](../../backend/app/storage.py) |
| Local execution and cluster orchestration | [`jobs.py`](../../backend/app/jobs.py) and [`cluster/`](../../backend/app/cluster/) |
| Optional AI and arbitrary Python | [Agent architecture](ai-agent.md) and [Python executor configuration](../install/reference/python-executor.md) |

## Verification

The architecture tests check that runtime modules and workers keep their dependencies out of tests and the HTTP entry point. They also check the visualization module's dependency boundary. The opt-in cluster suite exercises PostgreSQL, RabbitMQ and S3 with separate processes. Use operational acceptance for the target identity provider, network, Kubernetes placement, failover and workload. [Architecture tests](https://github.com/Shuhimer/Prism/blob/master/backend/tests/contracts/test_architecture.py) · [Development tests](../development/testing.md) · [Operational acceptance](../install/06-operations.md)

<a id="이번-점검의-실행-검증"></a>

Historical review results are available with their original environments and test counts. [Service review in Git history](https://github.com/Shuhimer/Prism/blob/168065440f25eb8834d6b195424d143385e658b7/docs/architecture/service.md) · [Validation records](https://github.com/Shuhimer/Prism/blob/master/docs/validation/README.md) · [Architecture decisions](decisions/README.md)
