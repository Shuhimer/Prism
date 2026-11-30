# Install on a personal computer

English · [한국어](01-local.ko.md)

[Installation guide](README.md) · [Requirements](00-requirements.md)

Choose source or Docker for a single user without sign-in.

## Run from source

Install Bash, GNU Make, Python 3.12, Node.js 22 or later and npm. [Download or clone the repository](README.md#get-the-source) and run these two commands from its root:

```bash
bash scripts/install.sh --mode local
bash scripts/run-local.sh
```

The installer installs dependencies and builds the web client. The launcher serves the web client and API. Data defaults to `backend/.local/`.

## Run with Docker

Install Bash and Docker. The initial build needs access to Docker Hub, Debian repositories, PyPI and npm.

```bash
bash scripts/install.sh --mode docker
bash scripts/run-local.sh --mode docker
```

The server uses the `prism:local` image and writes to `/scratch/data` on the `prism-local` volume.

## Verify the installation

Open `http://127.0.0.1:8000`. Under **Settings → My profile → Sign-in method**, check for the local single-user mode. Create a chart from a small CSV and save a dashboard. Press Ctrl+C in the terminal and run the same launcher to reopen your saved work. [User guide](../product/user-guide.md)

## Change the port or storage location

Copy the [example environment file](examples/local-install.env.example), edit it, and use the same file for installation and startup.

```bash
cp docs/install/examples/local-install.env.example .env.local
bash scripts/install.sh --env-file .env.local --dry-run
bash scripts/install.sh --env-file .env.local
bash scripts/run-local.sh --env-file .env.local
```

| Variable | Purpose |
| --- | --- |
| `PRISM_LOCAL_PORT` | Web and API port in both modes, bound to host loopback. Defaults to 8000. |
| `DATA_VIZ_DATA_DIR` | SQLite and data files for source mode. Use the same path to reopen saved data. |
| `PYTHON` | Python 3.12 executable used to create the virtual environment. |
| `PRISM_IMAGE` / `PRISM_LOCAL_VOLUME` | Docker image and volume. Defaults are `prism:local` and `prism-local`. |

## Connect a database or S3

Register a database or storage source under **Settings → Data connections** and select it under **Data → Data management**. Upload the database file for SQLite or DuckDB. Back up the local data directory's `.connector-key`, which protects connection credentials. [Data connectors](04-connectors.md)

## Workspaces and backup

Use **New workspace** on Home to separate your work. Back up the entire data directory, including default `local` data, the workspace directory `workspace-directory.sqlite3` and additional `workspaces/<id>/` files. When moving to a team service, install a separate cluster, register the sources again and verify dashboard references and sharing permissions. [Team installation](02-cluster.md) · [Full installation with AI, Python and email](08-full-service.md)

For development hot reload, manual Docker startup or testing the cluster path locally, see [Manual local setup](reference/local-manual.md).

The local launcher and default Docker command allocate Polars threads according to available CPU and memory. A single job defaults to a maximum of eight threads so interactive queries and background jobs can share resources. [Cluster workers](reference/cluster-capacity.md#worker-parallelism) run independent jobs in separate processes.
