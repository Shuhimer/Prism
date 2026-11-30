# Provision PostgreSQL, RabbitMQ and S3

English · [한국어](platform-services.ko.md)

[Installation guide](../README.md) · [Platform services](../03-platform.md)

These examples deploy infrastructure in your cluster. For managed services, check the same access and connection requirements.

## PostgreSQL

For managed PostgreSQL, provision a dedicated database/user, TLS, automated backups/PITR and a connection limit. Self-hosting example:

```bash
helm upgrade --install cnpg cnpg/cloudnative-pg \
  --version 0.29.1 -n cnpg-system --create-namespace --wait
kubectl apply -f https://github.com/rabbitmq/cluster-operator/releases/download/v2.23.2/cluster-operator.yml
kubectl -n rabbitmq-system rollout status deployment/rabbitmq-cluster-operator
kubectl apply -f docs/install/examples/platform.yaml
kubectl -n prism get clusters.postgresql.cnpg.io,rabbitmqclusters,pvc
```

[platform.yaml](../examples/platform.yaml) creates both PostgreSQL and RabbitMQ resources. Provision namespace `prism` and a default persistent StorageClass first. Connect to primary `prism-db-rw.prism.svc:5432`. Transfer the `uri` or `username`/`password` from generated Secret `prism-db-app` to `prism-runtime` through your secret-management process. Keep credentials out of logs. Validate CNPG CA and hostname. Production preflight requires `sslmode=verify-full`. `sslmode=require` does not perform equivalent validation. For a private CA, extend the image or mount a reviewed certificate file.

Migrations create/alter tables and indexes in a dedicated DB/schema. Grant the `prism` user schema `USAGE/CREATE` and ownership/alter privileges for existing Prism objects. Simple SELECT/INSERT permissions are insufficient. A superuser is unnecessary. App and migration hook use `PRISM_DATABASE_URL` from `runtime.existingSecret`. For a distinct migration account, explicitly extend the hook's Secret reference. URL-encode the password.

Three replicas still require backups. Plan node/AZ placement, PVC failure, a supported CNPG backup plugin and separate object bucket, WAL retention and PITR. Test restoration using [CNPG documentation](https://cloudnative-pg.io/documentation/) for your version.

## RabbitMQ

The operator and `RabbitmqCluster` create the queue service. The example endpoint is `prism-mq.prism.svc:5672` with Secret `prism-mq-default-user`. It uses internal plaintext AMQP for evaluation. For production apply [operator TLS configuration](https://www.rabbitmq.com/kubernetes/operator/using-operator) and connect with `amqps://...:5671/...`.

Create a dedicated `prism` vhost and user through RabbitMQ administration. Grant configure/write/read in that vhost to publishers and consumers. Encode the root vhost as `%2F`. Prism declares durable direct exchanges and queues `prism.interactive` and `prism.batch` with `x-queue-type=quorum`. Existing classic queues with the same names conflict. Plan migration before deployment. Validate queue-specific replication and Celery compatibility. A three-node RabbitMQ deployment alone does not replicate every queue. Restrict management access. Test outbox backlog during an outage and consumption after recovery.

## S3 object storage

For managed S3:

1. Select a dedicated private bucket and region.
2. Grant bucket-scoped List/Get/Put/Delete and required multipart privileges.
3. Configure versioning, server-side encryption and backup. Test recovery.
4. Avoid date-only expiration of current objects. App GC checks references.
5. Choose a browser-reachable endpoint. Direct uploads need PUT CORS for the exact origin. Even without direct upload, exports redirect to presigned downloads. If `runtime.s3PublicEndpoint` is empty, presigning uses internal `s3Endpoint`.

Parquet uses HTTP Range with `If-Match`, and `VersionId` when available. Verify correct `Content-Range`, `Content-Length`, ETag and version responses on S3-compatible providers. Test ranged reads, upload and export. Version-pinned reads need `GetObjectVersion` and version-specific GC needs `DeleteObjectVersion`. Administrative preflight also needs `GetBucketVersioning`, `GetEncryptionConfiguration` and, for direct upload, `GetBucketCORS`. Separate these checks and bucket administration privileges from app permissions as appropriate.

For IAM workload identity verify actual injection of projected tokens by the Pod identity webhook and the trust binding. `serviceAccount.annotations` alone is insufficient. The chart disables ordinary ServiceAccount token automount for API, interactive workers and dispatcher. The migration hook uses neither the app ServiceAccount nor ConfigMap and only performs DB migrations. Maintenance also lacks the app ServiceAccount. Extend the chart or apply a reviewed patch if cleanup requires S3 workload identity.

For evaluation you can install SeaweedFS. The repository integration tests also use an S3-compatible server. This example uses persistent PVCs with single components. Design separate HA infrastructure for production.

Create `/secure/path/seaweed-s3.json` outside the repository with mode 600 and random keys:

```json
{"identities":[{"name":"prism","credentials":[{"accessKey":"REPLACE_RANDOM_ACCESS_KEY","secretKey":"REPLACE_RANDOM_SECRET_KEY"}],"actions":["Admin","Read","Write","List","Tagging"]}]}
```

```bash
kubectl -n prism create secret generic prism-s3-auth \
  --from-file=seaweedfs_s3_config=/secure/path/seaweed-s3.json
helm upgrade --install lake seaweedfs/seaweedfs --version 4.52.0 \
  -n prism -f docs/install/examples/seaweed-values.yaml --wait --timeout 10m
kubectl -n prism get svc,pvc
```

Use the discovered S3 Service endpoint/port. Supply the above credentials privately to the administrative AWS CLI, then create the bucket. `PRISM_S3_ADMIN_ENDPOINT` must be reachable by the operator.

```bash
aws --endpoint-url "$PRISM_S3_ADMIN_ENDPOINT" s3api create-bucket --bucket prism
aws --endpoint-url "$PRISM_S3_ADMIN_ENDPOINT" s3api head-bucket --bucket prism
```

Use the example Admin credentials only for provisioning. Issue least-privilege bucket-scoped credentials for the production app. For self-hosted production plan filer metadata HA, master quorum, volume replication/capacity, TLS, failure domains and backups using the [SeaweedFS documentation](https://github.com/seaweedfs/seaweedfs/wiki). Validate provider-specific versioning, CORS and encryption with [preflight](../06-operations.md).
