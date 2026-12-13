# Installation guide

English · [한국어](README.ko.md)

Choose your environment. Run the commands from the root of the downloaded repository.

| Environment | Prerequisites | Start here |
| --- | --- | --- |
| Personal computer, from source | Bash, Python 3.12, Node.js 22, npm and GNU Make | [Local installation](01-local.md) |
| Personal computer, one Docker container | Bash, Docker and a persistent volume | [Run with Docker](01-local.md#run-with-docker) |
| Team with individual sign-in | Kubernetes, PostgreSQL, RabbitMQ, S3-compatible storage and organizational authentication | [Team installation](02-cluster.md) |
| Team with AI, Python and email | Team installation and the relevant external integrations | [Full installation](08-full-service.md) |

A local user can create several workspaces. Choose the team deployment for individual accounts and shared dashboards. [Multi-user support](00-requirements.md#multi-user-support)

For an internal deployment with a company identity provider or people directory, see [Connect an internal deployment](reference/enterprise-directory.md).

## Using the installer

Run `bash scripts/install.sh --help` for options. Choose `local` (default), `docker` or `cluster`. Use `--dry-run` to preview local actions or validate the cluster chart offline. Cluster dry-run renders the chart internally but does not print the manifests or check the cluster and runtime Secret.

Precedence is **command-line options → exported environment → environment file → defaults**. Pass a file with `--env-file PATH`. Write one `KEY=VALUE` per line. Blank lines and separate `#` comment lines are ignored. Matching outer quotes are removed. Literal `$`, `#`, `=` and backslashes inside values are preserved; values are not expanded and inline comments are part of the value. Duplicate keys are rejected. The file accepts `PRISM_*`, `DATA_VIZ_*`, `PYTHON`, `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_SESSION_TOKEN`; `PRISM_ROOT` and `PRISM_ENV_FILE` are reserved. Keep secrets outside the repository in a file readable only by its owner. [Local example](examples/local-install.env.example) · [Cluster example](examples/cluster-install.env.example)

On Windows, use Bash in WSL2. Scripts extracted from a ZIP also work with `bash scripts/install.sh` and `bash scripts/run-local.sh`.

## Operator references

| Task | Guide |
| --- | --- |
| Versions, networking and sizing | [Requirements](00-requirements.md) · [Cluster capacity](reference/cluster-capacity.md) |
| Platform services, sign-in and images | [Platform services](03-platform.md) · [Build and publish images](07-images.md) |
| Data sources and optional features | [Database, API and storage connections](04-connectors.md) · [AI, Python and email](05-options.md) |
| Acceptance, monitoring and recovery | [Operational checks](06-operations.md) · [Upgrade and recovery](reference/upgrade-recovery.md) |

<a id="소스-받기"></a>

## Get the source

Choose **Code → Download ZIP** in the [Prism repository](https://github.com/Shuhimer/Prism), extract it and open a terminal in the directory containing `scripts/install.sh` and `Dockerfile`. For example, for a master-branch ZIP:

```bash
unzip Prism-master.zip
cd Prism-master
```

Archive and directory names depend on the branch. The archive includes installation sources, locks, Dockerfiles, Helm configuration, guides and tools for operational checks, backup, recovery and Python isolation. For development tests, benchmarks, browser QA and validation records, clone the repository.

```bash
git clone https://github.com/Shuhimer/Prism.git
cd Prism
```

From the repository root, follow [Local installation](01-local.md) or [Team installation](02-cluster.md). For a team deployment with AI, Python and email, follow [Full installation](08-full-service.md).
