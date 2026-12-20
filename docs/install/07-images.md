# Build and publish container images

English · [한국어](07-images.ko.md)

[Installation guide](README.md) · [Requirements](00-requirements.md)

Run commands at repository root. Use Docker Engine, BuildKit/buildx and registry push access. The multi-stage app builds the web client with Node.js 22 and combines it with Python 3.12. The build host needs neither runtime installed locally.

## Images

| Image | Dockerfile and build context | Used for |
| --- | --- | --- |
| Prism app | Root `Dockerfile`, context `.` | Web, API, interactive/batch workers, dispatcher, migrations and maintenance |
| Scheduled backup and rehearsal | `deploy/backup/Dockerfile`, context `.` | PostgreSQL 17 clients and the [recovery procedure](../operations/backup-restore.md) |
| Python executor | `deploy/python-preparation/Dockerfile`, context its directory | User pandas/Polars code and result export |

The app image includes Chromium, Noto fonts, Java, unixODBC/FreeTDS and locked Python dependencies. Supply vendor JDBC JARs, Oracle thick-client libraries and external DB/AI/SMTP services separately. The executor includes pinned pandas, Polars, PyArrow and the runner. Extend and test that image for additional packages.

Before replacing a Trino deployment, review the [optional driver and its audit](04-connectors.md). Build and publish the backup image only for scheduled recovery.

## Local builds

```bash
docker build -t prism:local .
docker build -f deploy/backup/Dockerfile -t prism-backup:local .
docker build -t prism-python-preparation:local deploy/python-preparation
```

Start the app, check `/api/health` and verify volume access for UID 10001 using [Local Docker](reference/local-manual.md#run-one-docker-container). The executor needs no HTTP port. Test it with an actual DAG following [Python setup](reference/python-executor.md).

## Build and push release images

Build from a known source revision and choose a release tag you will never reuse. When tagging by Git SHA, use a clean working tree. Replace sample registry and tag below. Supply your own published image references.

```bash
export PRISM_REGISTRY=registry.example.com/analytics
export PRISM_RELEASE_TAG=REPLACE_WITH_RELEASE_TAG
# Log in using the registry's credential helper or password-stdin policy.
docker login registry.example.com

docker buildx build --platform linux/amd64 \
  --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
  -t "$PRISM_REGISTRY/prism:$PRISM_RELEASE_TAG" --push .
docker buildx build --platform linux/amd64 \
  -t "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG" --push deploy/python-preparation

docker buildx imagetools inspect "$PRISM_REGISTRY/prism:$PRISM_RELEASE_TAG"
docker buildx imagetools inspect "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG"
```

The example builds `linux/amd64`. For ARM64 or mixed nodes, validate DB drivers, Python wheels, Chromium and JDBC native dependencies on each architecture and publish a multi-architecture image. Record tag and digest and enable registry tag immutability. Set `image.digest` to the registry manifest digest (`sha256:` plus 64 lowercase hex digits) to pin the app, migration and workers. It overrides `image.tag`. Leave it empty for tag-based installs. The local Docker image ID is a different identifier. The Python `image` accepts a full reference, including a digest.

## Internal CAs, proxies and offline builds

Dockerfiles can accept a BuildKit secret containing the CA bundle for npm and pip downloads.

```bash
docker build --secret id=build_ca,src=/absolute/path/company-ca-bundle.pem \
  -t prism:local .
docker build --secret id=build_ca,src=/absolute/path/company-ca-bundle.pem \
  -t prism-python-preparation:local deploy/python-preparation
```

The secret configures build-time npm/pip trust. Configure apt, base-image pulls, Docker daemon/builders, proxy mirrors and runtime DB/S3/AI/SMTP CA trust separately. Keep certificate verification enabled. Keep tokens and DB passwords out of Dockerfiles, build arguments and layers.

For disconnected environments, mirror base images and npm/Python/apt repositories internally or import finished images from an approved builder. Include dependency locks, Helm chart, external platform images and JDBC JARs. Install runtime dependencies before deployment.

## Kubernetes pull credentials and values

Create a pull Secret in the namespace used by both the application and Python Jobs. This example uses a securely stored Docker authentication file. Keep that file outside Git.

```bash
kubectl create namespace prism --dry-run=client -o yaml | kubectl apply -f -
kubectl -n prism create secret generic registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/path/docker-config.json \
  --dry-run=client -o yaml | kubectl apply -f -
```

```yaml
image:
  repository: registry.example.com/analytics/prism
  tag: REPLACE_WITH_RELEASE_TAG
imagePullSecrets:
  - name: registry-pull
pythonPreparation:
  image: registry.example.com/analytics/prism-python:REPLACE_WITH_RELEASE_TAG
```

Enabling Python also requires an RWX PVC, enforced CNI isolation and RBAC. [Full deployment](08-full-service.md). Upgrade the app and executor in the same release. Older executors are incompatible with the current result handoff protocol (`--hold/--ready/--read/--export`).

## Before deployment

- Verify reproducible dependency installation, the web build and your image vulnerability/license policies.
- Confirm UID 10001, writable scratch, `/api/health` and `/api/ready`.
- On the target architecture test upload, charts, analysis, report capture and, if enabled, a small Python workflow.
- Verify that target nodes can pull images. Follow [Kubernetes installation](02-cluster.md) and the [upgrade procedure](reference/upgrade-recovery.md#upgrade).

Validate external integrations and concurrent user loads separately from image builds.

## Build runs out of disk

Check the driver with `docker info --format '{{.Driver}}'`. The `vfs` driver copies full layers per container and can require considerably more space than the image. Free Docker data-directory space and retry. [Capacity planning](reference/cluster-capacity.md#capacity-planning)

The app builds the UI and removes node_modules in the same layer. Both the app and scheduled recovery images copy sources before installing the runtime to limit full-layer copies on vfs. A source change can rerun dependency installation. Keep BuildKit caches private to trusted builds. Confirm free disk again before starting multiple containers.
