# Python preparation execution environment

English · [한국어](preparation-runtime.ko.md)

[Python node guide](preparation-python.md) · [Optional installations](../install/05-options.md)

## Local Docker

```bash
docker build -t prism-python-preparation:0.1 deploy/python-preparation
export PRISM_PYTHON_PREP_BACKEND=docker
export PRISM_PYTHON_PREP_IMAGE=prism-python-preparation:0.1
```

Restart the local API. The trusted backend service account needs access to the Docker daemon and bind paths on the same host. Never mount its socket into the user container. For production Kubernetes use the Job backend.

Containers run non-root with a read-only root, dropped capabilities, no privilege escalation, 64 PIDs, two CPUs, 2 GB memory and no network. They receive read-only inputs and per-execution temporary output storage. Service credentials, host environment and cluster tokens stay outside. The default Python timeout is 60 seconds, adjustable to 1–3,600. Input snapshots, output validation and profiling are outside the execution interval.

## Kubernetes

Push your executor image and provision a dedicated RWX PVC.

```yaml
pythonPreparation:
  enabled: true
  image: registry.example.com/prism-python-preparation@sha256:REPLACE_WITH_DIGEST
  existingClaim: prism-python-preparation
  memory: 2Gi
  maxOutputBytes: '1073741824'
  runtimeClassName: '' # Set to an installed sandbox RuntimeClass, e.g. gVisor or Kata.
```

Helm gives the batch worker the shared PVC and Kubernetes API token, with RBAC to create, inspect and delete Jobs. User code executes in a separate Job without a service token. Mounts are per execution. The Job uses non-root/read-only root/seccomp/capability restrictions, CPU/memory/ephemeral storage limits, an active deadline, zero retries and a TTL. A NetworkPolicy denies ingress and egress. Pull secrets follow the chart's existing `imagePullSecrets`.

Verify that the CNI enforces NetworkPolicy, other policies do not allow user Jobs, and PVC permissions work for UID/GID 10001. For hostile multi-tenant workloads use a sandbox RuntimeClass and dedicated execution nodes. Test image pulls, storage and networking on the target cluster.

`PRISM_PYTHON_PREP_MAX_BYTES` defaults to 1 GiB of output Parquet. Adjust container memory with `PRISM_PYTHON_PREP_MEMORY`. Size, quota and monitor the PVC separately. Kubernetes deadlines stop Jobs if a worker dies, although staging directories can remain. In local Docker a healthy worker removes a timed-out container. After worker death the container's parent process enforces the timeout and hostile code could interfere. Restrict local Docker to trusted development users. Inspect abandoned `prism-prep-*` containers. Remove old `run-*` directories only after verifying no active Job uses them. Protect temporary copies of source data and code under your access and retention policy.

## Output storage and upgrades

User code cannot write to the PVC or host. Docker mounts `/output` on tmpfs with the configured file limit plus 1 MiB for metadata, up to 4,096 inodes. `/tmp` has a separate 256 MiB limit. Kubernetes uses a memory-backed emptyDir with the same byte limit and charges its use to container memory. Storage exhaustion or OOM prevents publication.

Docker keeps the runner briefly and retrieves results with `docker exec`. In Kubernetes only the separate delivery container can write to the output PVC, with read-only access to user output. Both copy only regular, non-symlink `result.parquet` and `status.json`. The transfer enforces the result size cap and an 8 KiB status cap and publishes completed copies atomically. Other temporary files go away with the container or Job. Plan separately for concurrent memory, staged input and retained outputs.

**Rebuild the executor from `deploy/python-preparation/Dockerfile` and upgrade it alongside the API and workers.** Older runners lack the result-transfer protocol. Docker tests cover pandas, Polars, multi-file storage limits and symlink rejection. Kubernetes unit tests validate Job and delivery contracts. Run acceptance tests for actual image pull, RWX storage, CNI enforcement and failure recovery on your deployment.

## Verification

- `backend/tests/data/test_preparation.py` checks ordered steps, source preservation, invalid expressions and casts, sample/full differences, 350-column previews, HTTP jobs and Job contracts.
- Set `PRISM_RUN_PYTHON_CONTAINER_TESTS=1` for Docker tests covering GUI → Python → GUI, failure cleanup, pandas/Polars output, read-only inputs, non-root isolation, absent sockets/environment/network, and prevention of publication after timeout or code failure.
- `backend/tests/cluster/test_preparation_cluster.py` uses PostgreSQL/S3 to verify pinned versions during refresh, atomic publication, secondary sources, permission revocation and workspace isolation.
- `scripts/preparation-qa.py` tests 304 columns plus a second source, GUI/join/concat/branches, four outputs of 80/80/160/40 rows, node moves, preview, execution, config download, themes and mobile layout.
- `backend/tests/ai/test_preparation_agent.py` checks metadata tools, GUI/Python drafts, application without execution and exclusion of secrets. Browser tests use deterministic model responses to check code insertion, stale suggestions, chat continuity and no unintended execution. Check actual provider connectivity and output quality separately.
