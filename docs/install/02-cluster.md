# Deploy a team service

English · [한국어](02-cluster.ko.md)

[Installation guide](README.md) · [Requirements](00-requirements.md)

Deploy on Kubernetes for individual sign-in with organizational accounts. This procedure uses the installer. For Helm or GitOps, see [Manual Helm deployment](reference/helm-manual.md).

## Prerequisites

| Component | Required before installation |
| --- | --- |
| Kubernetes | Linux nodes, kubectl, Helm 3, Python 3, registry images and pull access, scratch space |
| Storage and jobs | PostgreSQL database with migration privileges, RabbitMQ vhost and account, private S3 bucket with object access |
| Organization sign-in | DNS and TLS, IdP, authentication proxy, initial administrator subject per workspace |

Provision managed or self-hosted services first. Examples use namespace `prism` and release `analytics`. [Platform services](03-platform.md) · [Build images](07-images.md)

## Configure users and workspaces

1. Have the IdP issue a unique subject (`sub`) per person. Assign collaborators a common team ID in the default `workspace` or additional `workspaces` claim. Without a default claim, Prism uses the subject as the default workspace. Membership is managed by the IdP administrator.
2. Configure the authentication proxy to manage browser sessions and forward a signed JWT for each user to the API in an `Authorization: Bearer` header. Match Helm issuer, audience and JWKS to the forwarded token. API clients can supply valid bearer tokens directly. [Authentication and ingress](03-platform.md#authentication-and-ingress)
3. In Helm `runtime.workspaceAdmins`, list the administrator's actual `sub` under the team ID. The first visitor does not automatically gain ownership. Verified members are registered on first access. Administrators manage roles and account status or pre-register subjects under **Settings → Account management**. Create sign-in accounts and change memberships at the IdP. [Values example](examples/cluster-values.yaml) · [Account roles](../product/accounts.md)

## Install using variables

**1. Prepare the environment file**

Copy the [cluster environment example](examples/cluster-install.env.example) to a private file outside the repository. Substitute a directory you control.

```bash
install -m 600 docs/install/examples/cluster-install.env.example /secure/prism/cluster.env
```

**2. Enter deployment variables**

Set `PRISM_KUBE_CONTEXT`, `PRISM_NAMESPACE` and `PRISM_RELEASE`. Supply actual image, origin, JWT, S3 and workspace administrator settings. `PRISM_HELM_VALUES` points to base values and optional `PRISM_HELM_OVERLAY` to an overlay. Later entries win in the order chart defaults → base → overlay → individual environment variables. The example base disables HPA and retention cleanup. [Full-service values](08-full-service.md)

**3. Prepare the runtime Secret**

Choose how to provide the Secret.

| `PRISM_SECRET_MODE` | Preparation | Reruns |
| --- | --- | --- |
| `existing` (default) | Create an operator-managed Secret in the target namespace. Pass its name only. Without `PRISM_RUNTIME_SECRET`, the installer uses `runtime.existingSecret` from values. | Reuse the Secret for installation and upgrades. |
| `create` | Provide `PRISM_DATABASE_URL`, `PRISM_BROKER_URL` and `PRISM_MODEL_SIGNING_KEY` in a private file or the process environment. Include encryption keys for enabled integrations. The installer account needs Secret creation permission and namespace creation if applicable. | Matching supplied keys allow reuse. A mismatch stops deployment. Use the operational rotation procedure to change credentials. |

`PRISM_DATABASE_URL` connects to Prism's PostgreSQL metadata database. Register source databases after installation under **Settings → Data connections**. For S3, use workload identity or supply `PRISM_S3_ACCESS_KEY_ID` and `PRISM_S3_SECRET_ACCESS_KEY`. Add `PRISM_S3_SESSION_TOKEN` for temporary credentials. [Runtime Secret and TLS](reference/helm-manual.md#runtime-secret)

**4. Check and deploy**

Validate the chart offline using Helm and Python 3. The dry run does not print the rendered manifests or verify cluster access or the runtime Secret. To inspect manifests, use the [manual Helm procedure](reference/helm-manual.md). The second command installs or upgrades the release in the selected context.

```bash
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env --dry-run
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env
```

Check readiness and sign in with two accounts to validate storage and authorization. For upgrades, reuse the namespace, release and production values/environment files to preserve enabled features and resource settings. For multiple overlays or GitOps, follow [Manual Helm deployment](reference/helm-manual.md). [Verify with two accounts](#verify-with-two-accounts)

## Verify with two accounts

Open the service in two independent browser profiles. Use an administrator A and member B in the same team. Assign an additional workspace only to A to check isolation.

| Location | Expected result |
| --- | --- |
| **Settings → My profile** for both accounts | Both use external authentication, with distinct IDs and administrator/member roles. |
| Home and settings for B | B sees the team workspace and cannot see A's private space. B's theme change leaves A's profile intact. Only A sees **Account management**. |
| Team dashboard | After A grants B view permission, B can open the dashboard and charts. Editing remains restricted. |

If both accounts appear as a local single user, check the API mode. If external accounts have the same ID, verify the proxy forwards per-user tokens. If only the team workspace is missing, inspect IdP membership claims.

Verify upload, chart persistence, job processing and recovery in the target environment. [Operational acceptance](06-operations.md#acceptance-checks)
