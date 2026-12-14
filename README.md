# Prism

English · [한국어](README.ko.md)

**Prism is a self-hosted analytics workspace for teams that explore data and publish interactive dashboards.** An analyst can clean and join datasets, test a hypothesis and publish the supporting charts and statistics in one browser workspace. A reader can then select a region, product or time period to explore the report.

[Build your first dashboard](docs/product/guide/first-dashboard.md) · [Install Prism](docs/install/README.md) · [Architecture](#architecture)

![Sales performance report with regional sales, monthly sales, channel share and monthly profit](docs/images/en-guide/dashboard-report.webp)

*This report uses the 1,440-transaction sample from the tutorial. Select a region in the bar chart to see its monthly sales trend.* [Try it with the sample CSV](docs/product/guide/first-dashboard.md)

## From a dataset to a report

| In the workspace | What an analyst can do |
| --- | --- |
| **Connect and prepare** | Import CSV, Parquet, JSON or Excel, or register a database query. Join sources, fix types and handle missing values in a reusable visual workflow. [Preparation guide](docs/product/guide/prepare-data.md) |
| **Explore and visualize** | Inspect distributions and missing values, switch chart axes, or plot several measures against the same X column. [Chart builder](docs/product/charts.md) |
| **Test and interpret** | Start with a question such as “Does average transaction value differ by region?” Choose a suitable test, inspect group sizes and estimates, and save the result beside its chart. [Read an analysis result](docs/product/guide/read-results.md) |
| **Publish and explore** | Arrange charts, tables and saved analyses on a canvas. Link selections across datasets through mapped columns, share dashboards, or schedule reports by email. [Dashboard guide](docs/product/dashboards.md) |

An optional AI agent can inspect workspace metadata, ask follow-up questions, run analyses and create dashboards using the caller’s permissions. [Working with the agent](docs/product/agent-app-control.md)

## Start locally

For a single-user workspace, install Bash, GNU Make, Python 3.12, Node.js 22 or later and npm. From the repository root run:

```bash
bash scripts/install.sh --mode local
bash scripts/run-local.sh
```

Open http://127.0.0.1:8000 and follow the [first dashboard tutorial](docs/product/guide/first-dashboard.md). Your local data defaults to `backend/.local/`. For Docker and persistent storage options, follow the [local installation guide](docs/install/01-local.md).

## Architecture

The React and TypeScript client handles chart rendering, table navigation and dashboard interactions. FastAPI checks access and runs queries on the server. Prism uses Parquet and Polars for columnar processing and DuckDB for selected queries, including operations that can spill to disk.

The diagram follows a background job in a team deployment. Interactive queries can also be served directly by the API. [Service architecture](docs/architecture/service.md)

```mermaid
flowchart TD
    Browser["Browser workspace"] --> API["FastAPI"]
    API -->|Record job| DB["PostgreSQL · catalog, jobs and outbox"]
    DB -->|Pending work| Dispatch["Dispatcher"]
    Dispatch --> Broker["RabbitMQ"]
    Broker --> Workers["Celery workers · interactive and batch"]
    Workers -->|Update job status| DB
    Workers -->|Read datasets and write results| Store["S3-compatible object storage"]
    API -->|Read datasets and results| Store
```

| Deployment | How it runs |
| --- | --- |
| **Personal workspace** | One API process, SQLite, local files and an in-process job queue. Run from source or Docker. [Local setup](docs/install/01-local.md) |
| **Team service** | Deploy with Helm on Kubernetes and configure organizational sign-in. Scale API replicas and worker pools separately. More workers allow more jobs to run concurrently. [Cluster setup](docs/install/02-cluster.md) · [Sizing](docs/install/reference/cluster-capacity.md) |

## Documentation

| Goal | Start here |
| --- | --- |
| Run on your computer | [Requirements](docs/install/00-requirements.md) · [Local installation](docs/install/01-local.md) |
| Set up a team service | [Kubernetes](docs/install/02-cluster.md) · [Images, deployment and optional integrations](docs/install/08-full-service.md) |
| Learn the product | [User guide](docs/product/user-guide.md) · [Chart and analysis reference](docs/product/reference/README.md) |
| Manage access, reports and backups | [Accounts and roles](docs/product/accounts.md) · [Operations](docs/operations/README.md) · [MCP](docs/operations/mcp.md) |
| Work on Prism | [Developer guide](docs/development/README.md) · [Architecture decisions](docs/architecture/decisions/README.md) |

[Documentation index](docs/README.md) · [Change history (Korean)](CHANGELOG.md) · [Security policy](SECURITY.md)

Contact the repository owner about redistribution and reuse terms.
