# Deploy directly with Helm

English · [한국어](helm-manual.ko.md)

[Installation guide](../README.md) · [Team installation](../02-cluster.md)

Use this procedure with GitOps or multiple values files. Examples use release `analytics` and namespace `prism`.

## Prepare images

[Build and publish images](../07-images.md) covers BuildKit, dependency locks, private CAs/proxies, CPU architectures and the separate Python executor. Use reproducible commit tags or supported digest references. Supply images you have actually published.

```bash
kubectl create namespace prism --dry-run=client -o yaml | kubectl apply -f -
```

For a private registry create a `kubernetes.io/dockerconfigjson` Secret first and add `imagePullSecrets: [{name: registry-pull}]` to values. Use CI or a secret manager for credentials. Migration hooks need the same pull permission.

Set Helm `image.repository` and `image.tag` to the published path and revision. Build and push before running Helm.

## Runtime Secret

Use Kubernetes encryption-at-rest and RBAC or an external secret manager. For file-based injection, create a file outside the repository with mode 600 and set the keys below. URL-encode special characters in URL passwords.

```dotenv
PRISM_DATABASE_URL=postgresql://prism:URL_ENCODED_PASSWORD@postgres.example.com:5432/prism?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt
PRISM_BROKER_URL=amqps://prism:URL_ENCODED_PASSWORD@rabbit.example.com:5671/prism
PRISM_MODEL_SIGNING_KEY=REPLACE_WITH_RANDOM_STABLE_KEY_AT_LEAST_32_BYTES
AWS_ACCESS_KEY_ID=REPLACE_IF_NOT_USING_WORKLOAD_IDENTITY
AWS_SECRET_ACCESS_KEY=REPLACE_IF_NOT_USING_WORKLOAD_IDENTITY
```

Production preflight requires PostgreSQL `sslmode=verify-full` for certificate and hostname validation. The example `sslrootcert` points to the image's OS CA bundle. For a private CA, build it into the image or mount the file. Provide the same path to the migration Job. A path string in a Secret cannot supply the actual certificate file.

Keep `PRISM_MODEL_SIGNING_KEY` identical across Pods and redeployments. Generate it once, e.g. with `python -c 'import secrets; print(secrets.token_hex(32))'`, and keep it in the secret store. See [Connectors](../04-connectors.md) for `PRISM_CONNECTOR_ENCRYPTION_KEY` and [Optional features](../05-options.md) for AI/SMTP keys. Replace all `REPLACE_*` placeholders. Remove both static AWS key lines when using workload identity.

```bash
kubectl -n prism create secret generic prism-runtime \
  --from-env-file=/secure/path/prism-runtime.env
```

Replace `/secure/path` with a restricted directory. Use `--from-env-file` to create the Secret from the file. Provision Secret, bucket, RabbitMQ vhost and permissions first. Put the DB URL in the Secret because migrations run before the ConfigMap exists. Apply later Secret changes through your management tooling and roll the app Deployments to reload environment variables.

## Prepare values and install

Copy [cluster-values.yaml](../examples/cluster-values.yaml) and replace placeholders. For AWS's default S3 endpoint use `s3Endpoint: ''` and `s3AddressingStyle: auto`. For self-hosted S3 configure its TLS endpoint and provider-specific addressing style.

```bash
cp docs/install/examples/cluster-values.yaml /secure/path/prism-values.yaml
helm lint deploy/helm/prism -f /secure/path/prism-values.yaml
helm template analytics deploy/helm/prism -n prism \
  -f /secure/path/prism-values.yaml > /tmp/prism-rendered.yaml
helm upgrade --install analytics deploy/helm/prism -n prism \
  -f /secure/path/prism-values.yaml --wait --timeout 10m
kubectl -n prism get pods,svc,jobs
```

The default is two API, two interactive workers, two batch workers and two dispatcher replicas. The migration Job applies pending ordered migrations. Check it succeeded before expecting API readiness. The API's Kubernetes Service is **`analytics-prism:80`**.

```bash
kubectl -n prism port-forward service/analytics-prism 8000:80
```

Check health and readiness from another terminal.

```bash
curl --fail http://127.0.0.1:8000/api/health
curl --fail http://127.0.0.1:8000/api/ready
```

`/api/health` checks process liveness and `/api/ready` checks service readiness. Successful migration hooks are removed. For failures inspect `kubectl -n prism logs job/analytics-prism-migrate` and `helm -n prism status analytics`. Verify protected APIs reject unauthenticated access. Complete [OIDC proxy configuration](../03-platform.md#authentication-and-ingress) before exposing the service to browsers.
