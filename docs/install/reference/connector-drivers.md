# JDBC drivers and shared cloud identities

English · [한국어](connector-drivers.ko.md)

[Installation guide](../README.md) · [Data connections](../04-connectors.md)

## Register a custom JDBC driver

1. Verify the vendor's JAR, driver class, URL format, license and integrity.
2. Upload the approved JAR to the service's S3 bucket and record its SHA-256 digest.
3. Add the object to Helm values. An init container downloads it into the driver directory.

```yaml
runtime:
  jdbcDriverObjects:
    - key: approved-jdbc/vendor-driver.jar
      sha256: REPLACE_WITH_64_LOWERCASE_HEX_SHA256
```

4. In administrator connection settings, choose **Custom JDBC**. Save the JAR filename, driver class, vendor JDBC URL, username, password and permitted tables.
5. Test the connection and import a real table. Verify timeout, types and row count. The standard app image includes Java. Following JAR deployment, manage the connection in the UI.

## Shared cloud identity policy

Cluster mode denies use of shared IAM/ADC credentials until a deployment administrator approves the destination. This applies to S3 without UI access keys, GCS, BigQuery, Athena, Delta and Iceberg. Iceberg may use the shared identity to read data files even with a catalog credential.

In `PRISM_CONNECTOR_IDENTITY_POLICY`, map **workspace ID → connection alias → kind and settings**. Copy the complete public `kind` and `settings` from the corresponding `GET /api/admin/connections` entry. Include stored optional empty fields and `resource_id`. Exclude credentials, `credential_fields`, `revision` and `enabled`. Bucket, prefix, endpoint, permitted tables and other stored public settings must match exactly.

For the following example connection, put this entry in `connector-policy.patch.yaml` and merge it into the existing runtime Secret:

```yaml
stringData:
  PRISM_CONNECTOR_IDENTITY_POLICY: >-
    {"workspace-a":{"source":{"kind":"s3","settings":{"bucket":"tenant-a","prefix":"approved/"}}}}
```

```bash
kubectl patch secret prism-runtime -n prism --type merge --patch-file connector-policy.patch.yaml
kubectl rollout restart deployment -n prism -l app.kubernetes.io/instance=prism
```

Use your namespace, release name and `runtime.existingSecret`. There is no Helm field named `runtime.connectorIdentityPolicy`. API, workers and dispatcher read the shared Secret. A Secret-only change requires restarting the processes. Local mode accepts the same JSON and can use the single operator's shared identity.

A missing or invalid policy, mismatched workspace or alias, or settings drift causes rejection before cloud access. Register policies when upgrading existing shared-identity connections. After changing a resource or endpoint in the UI, update the policy and verify both testing and import. Scope service IAM to the required resources.

S3 connections with explicit credentials can use internal HTTP S3/MinIO without this identity policy. HTTPS files and REST JSON require HTTPS. Enforce network reachability with DNS, firewall and egress controls. `PRISM_AI_ALLOWED_HOSTS` applies to AI providers only. The identity policy does not restrict arbitrary network destinations for connections with explicit credentials.

## Network destination policy

HTTPS files, REST JSON and S3 `endpoint_url` destinations are resolved by the API and workers. Hosts resolving to loopback, link-local (including 169.254.169.254), private, reserved, multicast or unspecified addresses are rejected, and the connection is pinned to the validated address. For private-network deployments, set `PRISM_CONNECTOR_ALLOWED_HOSTS` on API and worker services to a comma-separated list of exact hostnames, IPs and CIDR ranges, for example `PRISM_CONNECTOR_ALLOWED_HOSTS=minio.internal.example.com,10.20.0.0/16`. SFTP and SQL/JDBC hosts are not restricted by this setting.

S3 validates the actual request authority on each connection attempt, including any virtual-host bucket name or regional endpoint selected by the SDK. See the [corporate egress proxy settings](../04-connectors.md#corporate-egress-proxy).
