# Platform services and organization sign-in

English · [한국어](03-platform.ko.md)

[Installation guide](README.md) · [Team installation](02-cluster.md)

If using managed databases, queues or storage, obtain their endpoints and permissions. Browser sign-in requires an IdP and an authentication proxy.

## Cluster topology

```mermaid
flowchart LR
  U[Browser] --> G[HTTPS Ingress / OIDC proxy]
  G --> A[FastAPI and static web client]
  I[OIDC IdP] --> G
  A --> P[(PostgreSQL metadata)]
  A --> S[(S3 sources and results)]
  D[Dispatcher / scheduler] --> P
  D --> Q[RabbitMQ]
  Q --> W[Interactive and batch Celery workers]
  W --> P
  W --> S
  W --> E[Optional databases, files and lakehouses]
  W --> J[Optional isolated Python Job and RWX PVC]
  W --> M[Optional SMTP]
  A --> L[Optional OpenAI-compatible model API]
  W --> L
```

## Installation order and external charts

The external chart versions below pin the examples. Check availability, Kubernetes support and security advisories for the versions your organization has tested. Validate upgrades individually and avoid automatically tracking `latest`.

```bash
kubectl create namespace prism
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm repo add traefik https://traefik.github.io/charts
helm repo add oauth2-proxy https://oauth2-proxy.github.io/manifests
helm repo add seaweedfs https://seaweedfs.github.io/seaweedfs/helm
helm repo update
```

Reuse an existing Ingress controller or database operator where available. Production platform services may use dedicated namespaces or node pools. These examples use namespace `prism`.

To host PostgreSQL, RabbitMQ and S3 yourself, see [Storage and job queue](reference/platform-services.md) for commands and permissions.

<a id="인증과-외부-진입점"></a>

## Authentication and ingress

Register an OIDC client at the IdP. The proxy handles HTTPS and browser sign-in and forwards each user's signed JWT in the `Authorization: Bearer` header. Match issuer, audience and JWKS to Helm. Restrict external access that bypasses the gateway. [Keycloak, Ingress and proxy example](reference/oidc-gateway.md)

## Choose between workspaces

Include a string array `workspaces` alongside the default `workspace` claim. For example:

```json
{"sub":"alice","workspace":"sales","workspaces":["sales","research"]}
```

`PRISM_JWT_WORKSPACE_CLAIM` (default `workspace`) identifies the default workspace. `PRISM_JWT_WORKSPACES_CLAIM` (default `workspaces`) lists additional memberships. In Helm set `runtime.workspaceClaim` and `runtime.workspacesClaim`. The list accepts at most 100 IDs of 1–200 characters each. Omitting it preserves single-workspace behavior. Without a default claim the subject workspace is included.

The Home selection is sent through the API's `__workspace` query parameter. On every request the API verifies membership against the validated token. It ignores arbitrary `X-Workspace` headers. Restrict both claims to IdP administrators. Membership changes take effect with a new token, so configure refresh and expiration. Account suspension is checked separately on every request.

Open two accessible workspaces in separate tabs. Check dataset, job and dashboard isolation, HTTP 403 for an unauthorized workspace, workspace administrator roles and dashboard sharing. [Workspace guide](../product/workspaces.md)

## Resources for optional features

Queries, charts and structured preparation can run without an RWX PVC or Job creation privileges. For user-written Python, complete [Optional features](05-options.md) and [Build images](07-images.md), then provide:

- A separate executor image and an existing namespace-scoped RWX PVC writable by UID/GID 10001. The operator owns PVC creation, sizing and quota.
- With `pythonPreparation.enabled: true`, only the batch worker automatically mounts a ServiceAccount token. Its namespace Role permits `create/get/delete` on `batch/jobs`, without Pod or Secret read access.
- Each dynamic Job uses a `python` container for user code and an `export` container for trusted result copying. Input uses a read-only PVC subPath. Code writes to a memory emptyDir. Only the exporter writes approved output to the PVC. Jobs receive no ServiceAccount token.
- A deny-all ingress/egress NetworkPolicy targets `prism-python-preparation=true`. Verify enforcement by the CNI and support for the filesystem CSI and RuntimeClass. Build required packages into the image.

For data connections, AI and SMTP, configure API/worker egress and keep stable copies of `PRISM_CONNECTOR_ENCRYPTION_KEY`, `PRISM_AI_ENCRYPTION_KEY` and `PRISM_SMTP_ENCRYPTION_KEY`. Connectors can fall back to the AI key. Preserve whichever configuration was first used on redeploy and restore. Report capture needs the app image's Chromium and fonts. [Optional features](05-options.md) · [Acceptance](06-operations.md) · [Resource budgets](reference/cluster-capacity.md)
