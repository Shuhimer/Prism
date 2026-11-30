# Deploy a team service with all integrations

English · [한국어](08-full-service.ko.md)

[Installation guide](README.md) · [Team installation](02-cluster.md)

Use this sequence for Kubernetes with data connections, AI, arbitrary Python preparation and scheduled email. To extend an existing team service, start with its current values and add the integrations you need.

## 1. Prepare services and authentication

| Component | Prerequisites |
| --- | --- |
| Team service | PostgreSQL, RabbitMQ, private S3-compatible bucket, organization sign-in and public HTTPS origin. Browsers must reach presigned object URLs. [Platform services](03-platform.md) |
| Data sources | Access and drivers for target databases, storage and APIs. [Connectors](04-connectors.md) |
| AI | Model API address and allowed hosts. [AI providers](reference/ai-provider.md) |
| Python | Separate executor image, dedicated RWX PVC writable by UID/GID 10001 and CNI enforcing NetworkPolicy. [Executor and CNI](reference/python-executor.md) |
| Email | SMTP account and sender, Chromium and fonts in app image. [Scheduled email](reference/smtp.md) |

## 2. Prepare images and secrets

Build and publish the app and Python executor images. Supply a pull Secret for a private registry. [Build and publish images](07-images.md)

Supply the runtime Secret before installation. Migrations use it too. [Runtime Secret](reference/helm-manual.md#runtime-secret)

| Secret value | Purpose |
| --- | --- |
| `PRISM_DATABASE_URL`, `PRISM_BROKER_URL`, `PRISM_MODEL_SIGNING_KEY` | Metadata DB, job queue and fitted-model signing |
| S3 credentials or workload identity | App and worker access to source and result objects |
| `PRISM_CONNECTOR_ENCRYPTION_KEY`, `PRISM_AI_ENCRYPTION_KEY`, `PRISM_SMTP_ENCRYPTION_KEY` | Encrypt stored credentials. Generate and back up Fernet keys and supply the same keys on reinstall. |
| `PRISM_AI_ADMIN_SUBJECTS` | JSON array of account IDs allowed to administer shared models |

Set bootstrap workspace administrators in Helm `runtime.workspaceAdmins`. Register source database and API URIs/tokens in the administration UI after deployment.

## 3. Prepare values and install

Copy the two values files beside the `cluster.env` from [Team installation](02-cluster.md#install-using-variables). Replace `/secure/prism` with your protected operations directory.

```bash
install -m 600 docs/install/examples/cluster-values.yaml /secure/prism/cluster-values.yaml
install -m 600 docs/install/examples/full-values.yaml /secure/prism/full-values.yaml
```

Check the base file's image, domain, authentication and S3 values. In the overlay replace `pythonPreparation.image`, `pythonPreparation.existingClaim` and `runtime.aiAllowedHosts` with the executor reference, RWX claim and AI hosts. Put the two paths below in `cluster.env`. Individual environment variables take precedence over the overlay, then base values.

```dotenv
PRISM_HELM_VALUES=/secure/prism/cluster-values.yaml
PRISM_HELM_OVERLAY=/secure/prism/full-values.yaml
```

```bash
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env --dry-run
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env
kubectl -n prism get pods,jobs,pvc
```

Preview before applying to the target cluster. With Helm directly, pass the base file first and overlay second. [Manual Helm deployment](reference/helm-manual.md#prepare-values-and-install)

## 4. Verify each integration

| Role | Check |
| --- | --- |
| Team administrator and member | Sign in with separate browser profiles and verify account, workspace and dashboard permissions. [Two-account check](02-cluster.md#verify-with-two-accounts) |
| Connection administrator and user | Register a source, then select the connection, test SQL and register a dataset as the user. For file databases, verify upload, replacement and refresh. |
| AI model user | Register a discovered or manually entered model ID and create a chart in chat. Check personal/shared model permissions. |
| Python user | Run a Python node in a workflow. Check output dataset, job status and executor isolation. |
| Mail administrator and report user | Test SMTP, schedule delivery from a dashboard, and check PNG, delivery time and run history in a test inbox. |

With a real user, upload files, prepare multiple sources, analyze and chart data, then filter and share a dashboard. For online sources, confirm charts show new values after scheduled refresh. [Acceptance and troubleshooting](06-operations.md)

Enable direct S3 upload and autoscaling as needed. Before enabling cleanup, review retention, backups and deletion targets. [Optional features](05-options.md) · [Retention and recovery](reference/upgrade-recovery.md) · [Load sizing](reference/cluster-capacity.md)
