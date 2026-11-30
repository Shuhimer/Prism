# Configure isolated Python preparation

English · [한국어](python-executor.ko.md)

[Installation guide](../README.md) · [Optional services](../05-options.md)

GUI calculations, replacements, joins, concatenation and workflow graphs run without Airflow. To run user-authored pandas or Polars code, use a local Docker executor or Kubernetes Jobs.

## Local Docker executor

Run the API on a host where the Docker daemon sees the same filesystem paths.

```bash
docker build -t prism-python-preparation:local deploy/python-preparation
export PRISM_PYTHON_PREP_BACKEND=docker
export PRISM_PYTHON_PREP_IMAGE=prism-python-preparation:local
# Set the daemon path only when using a non-default socket.
# export PRISM_PYTHON_DOCKER_HOST=unix:///actual/path/docker.sock
make api
```

Docker access grants extensive host privileges. Grant it only to the trusted local backend. A Docker socket mount alone does not provide the required shared paths. Keep the socket and service credentials out of the user container.

## Kubernetes executor

1. Build and publish an executor image that workers can pull.
2. Provision a dedicated ReadWriteMany PVC with a suitable CSI driver and StorageClass, such as NFS, EFS, Filestore or CephFS.
3. Allow UID/GID 10001 to write to it and set capacity and quota. Multi-node batch workers need RWX storage.
4. Verify that the CNI enforces NetworkPolicy. Install and test a sandbox RuntimeClass, such as gVisor, for untrusted code.

```bash
docker build -t "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG" deploy/python-preparation
docker push "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG"
```

Example PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prism-python-work
  namespace: prism
spec:
  accessModes: [ReadWriteMany]
  storageClassName: REPLACE_WITH_RWX_STORAGE_CLASS
  resources:
    requests:
      storage: 100Gi
```

Helm values:

```yaml
pythonPreparation:
  enabled: true
  image: registry.example.com/analytics/prism-python:REPLACE_WITH_COMMIT_SHA
  existingClaim: prism-python-work
  memory: 2Gi
  maxOutputBytes: '1073741824'
  runtimeClassName: '' # Name of an installed sandbox runtime, if available
```

Only the batch worker mounts the PVC at `/python-preparation` and receives the Kubernetes service-account token. Namespace RBAC grants `create,get,delete` on batch Jobs. The user Job has no service-account token, runs as UID/GID and fsGroup 10001, drops capabilities, uses a read-only root and has a separate process namespace. The chart denies ingress and egress for pods labeled `prism-python-preparation=true`. Check CNI enforcement and overlapping allow policies.

Each run gets a read-only input directory on the PVC. The user container writes outputs to Docker tmpfs or Kubernetes memory emptyDir, limited to `maxOutputBytes + 1 MiB`. Its `/tmp` is limited to 256 MiB. Docker also limits output to 4,096 inodes. Include scratch space in the container memory budget.

Docker reads two files from the `--hold` runner under time and byte limits. On Kubernetes a trusted exporter mounts scratch read-only and the run's output directory writable. It atomically copies regular, non-symlink `result.parquet` (configured maximum) and `status.json` (8 KiB). The exporter has a 128 MiB memory limit. Other files disappear with scratch.

**Upgrade the API, worker and executor images together.** Older images lack the `--hold/--ready/--read/--export` protocol. Use immutable tags or digests. Generated Jobs inherit configured `imagePullSecrets`. Size the PVC for concurrent staging, verified outputs and retention. Supply the RWX CSI and sandbox runtime separately. Bake approved Python packages into the executor image. Package downloads and connections to external databases require network access that the isolated Job does not have.

Test a GUI → Python workflow with two outputs, timeout and memory failures, isolation between run directories and blocked egress. [Input and output conventions](../../product/data-preparation.md)

## Verify CNI enforcement before enabling untrusted code

`tools/python_isolation_smoke.py` compares a control Job and an executor-labeled Job in the same namespace with the same image and runtime. Supply **two reachable numeric IP:port targets**, one internal and one external, approved for the test. The probe opens TCP connections without DNS, credentials or request bodies. Replace the example IPs with real test endpoints.

```bash
# Print a JSON manifest for review.
python tools/python_isolation_smoke.py --namespace prism \
  --image REGISTRY/prism-python@sha256:ACTUAL_DIGEST \
  --internal-target 10.0.0.10:443 --external-target 203.0.113.10:443 \
  > /secure-reports/python-isolation-jobs.json
# Use the deployed image, runtime class and pull secret in the approved context.
python tools/python_isolation_smoke.py --namespace prism --context APPROVED_CONTEXT \
  --image REGISTRY/prism-python@sha256:ACTUAL_DIGEST \
  --internal-target 10.0.0.10:443 --external-target 203.0.113.10:443 \
  --execute > /secure-reports/python-isolation-result.json
```

Set `--runtime-class NAME` and `--image-pull-secret NAME` to match the installation if required. Only `--execute` creates, reads and deletes the two uniquely named Jobs. It does not modify Services, NetworkPolicies or Secrets. On interruption, inspect the relevant Jobs labeled `prism-isolation-smoke`. The 600-second Job TTL requires a running TTL controller.

| Exit | Meaning |
| --- | --- |
| 0 | Control reached both targets and the executor was blocked from both. |
| 1 | Executor reached a target. |
| 2 | Inconclusive, for example due to a blocked control, scheduling, image or authorization failure. |

Enable untrusted Python only after a conclusive pass. If namespace policy blocks the control, arrange reachable approved control endpoints without weakening production deny policies. The probe covers two TCP routes. Verify ingress, DNS, other destinations and label combinations as appropriate. Inspect actual executor PVC subpaths, output transfer and absence of the service-account token. Repeat after CNI, policy, runtime or image changes. Development tests cover manifest generation and result classification. Production enforcement must be checked on the target cluster.
