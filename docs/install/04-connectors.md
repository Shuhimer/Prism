# Connect analytical data sources

English · [한국어](04-connectors.ko.md)

[Installation guide](README.md) · [Using data connections](../product/data-connections.md)

Provide data sources reachable by the API and workers. A workspace administrator registers their connection information.

## Register in administration settings

1. Open the workspace and choose **Settings → Data connections → Add connection**.
2. Search for a database, storage, lakehouse or API type. Enter a name, allowed tables/paths and credentials. For SQL, enter one `schema.table` per line. For BigQuery use `project.dataset.table`.
3. The default timeout is 60 seconds, configurable from 1 to 3,600. Save and run **Test connection**. The result shows what was checked. SQL verifies login and `SELECT 1`, object storage probes the bucket/container, and lakehouses probe table metadata. HTTPS file sources check the base URL with HEAD, so a server without HEAD support can behave differently during import.
4. Under **Data → Data management → Import / Connect → Data connection**, import the source to verify table access and full extraction. Users can override the timeout supplied by the administrator.

Prism offers 21 connection types (10 databases, JDBC, five storage types and five lakehouse/API types). File upload and server file import need no connection registration. [Step-by-step guide](../product/data-connections.md)

Connections belong to the workspace. Passwords, DSNs and tokens are encrypted and omitted from lists, API responses and queue messages. Leave a saved credential field blank to keep its value. Disabling a connection prevents new imports and online refreshes while preserving snapshots. An online dataset reference blocks deleting the connection. You can still disable it.

**Local installation.** Back up the data volume's `.connector-key` with metadata. It is created with mode 0600. Losing it prevents decryption of saved credentials.

**Cluster.** Apply migration `data-connections-v1`. Put a Fernet `PRISM_CONNECTOR_ENCRYPTION_KEY` in the runtime Secret and inject it into the API and every worker. A separate key is recommended. If absent, the app uses `PRISM_AI_ENCRYPTION_KEY`. Saving credentials requires a valid key. Re-encrypt existing credentials before changing keys. The cluster does not use the local `.connector-key` file.

Provision cloud workload identity/ADC/IAM, drivers, JDBC JARs, SFTP known_hosts and networking in the deployment environment. Certain SDK metadata operations (e.g. Delta) follow SDK-specific timeouts. The configured duration is not a strict deadline for the entire job.

## Corporate egress proxy

Registered HTTPS files, REST JSON and S3 connections use direct connections by default. Set `PRISM_CONNECTOR_PROXY_URL=https://proxy.example.com:8443` on the API and every worker to route these connections through a TLS-protected HTTP CONNECT proxy. The proxy must allow CONNECT to numeric IPv4 or bracketed IPv6 authorities on the destination port. Prism resolves and validates every origin address locally, then tunnels to an approved IP while using the original hostname for TLS and the original authority for the HTTP Host header and S3 signing. Install your proxy CA in the API and worker system trust stores when it uses a private CA.

For Basic proxy authentication, set `PRISM_CONNECTOR_PROXY_SECRET_ENV=PRISM_CONNECTOR_PROXY_AUTH` and inject `PRISM_CONNECTOR_PROXY_AUTH` from the deployment secret store as JSON with string fields `username` and `password`. For Helm deployments, add these settings and the secret value to the existing runtime Secret. Keep credentials out of the proxy URL.

Set `PRISM_CONNECTOR_PROXY_BYPASS` to a comma-separated list of exact hostnames, leading-dot domain suffixes, IPs or CIDRs. IP/CIDR bypass requires every resolved address to match the same entry. Bypass connections still follow the [destination allowlist](reference/connector-drivers.md#network-destination-policy). A proxy error fails the connection. Remove the proxy URL, bypass and secret reference settings to restore direct connections.

Plain HTTP origins require an explicit bypass when the corporate proxy is enabled. Plain HTTP proxies, SOCKS, forwarding proxies, non-Basic proxy authentication and proxying SQL/JDBC, SFTP or other SDK connectors are unsupported. Operator-managed blob storage, signed upload URLs and JDBC bootstrap use their own deployment network settings.

## Enter source URIs

The URI placeholder changes by database type. Use Oracle service_name, SQL Server ODBC driver or Snowflake warehouse/role as applicable. For SQLite and DuckDB, upload a file. Saving populates the list of regular tables. Placeholders show examples only. Percent-encode reserved characters in passwords.

Connection registration uses the UI. For connections previously declared only through `PRISM_EXTERNAL_CONNECTORS` or credential environment variables, register the same alias and allowed tables in the same workspace. Existing UI connections remain valid. Supply drivers, runtime cloud identity and encryption keys at deployment time.

In **Data → Data management → Import / Connect → Data connection**, select the connection, enter SQL and parameters, test it, then register the dataset. Storage/lake sources select object keys or resources. New remote SQL datasets default to refreshing every **60 minutes**. Set another interval or leave it blank for manual refresh. Existing schedules persist. Replace uploaded SQLite/DuckDB files to refresh them. Connection timeouts default to **60 seconds**, range **1–3,600**. Job deadlines and driver cancellation are separate. Import defaults are `PRISM_CONNECTOR_MAX_ROWS=100000000` and `PRISM_CONNECTOR_MAX_BYTES=5368709120`. Tune these against capacity. Neither imposes a 256-column limit.

## Source prerequisites

| Source | Check |
| --- | --- |
| Remote database | Driver URI, TLS, permissions and read-only account with allowed tables. [Ten database types](reference/connector-sources.md#databases) |
| SQLite or DuckDB | Upload a database and confirm its tables. Replace the file on the same connection to refresh it. [File database upload](reference/connector-sources.md#upload-or-replace-a-sqlite-or-duckdb-snapshot) |
| Object storage, lakehouses and APIs | Paths, catalogs/API resources and authentication. [Registration fields](reference/connector-sources.md#files-object-stores-lakehouses-and-apis) |
| JDBC and cloud credentials | Deploy drivers and scope the identity available to each workspace. [Drivers and authentication](reference/connector-drivers.md) |

## Accept a connection

Check DNS/TLS/authentication, allowed table or path discovery, a small import, types/row counts/NULLs/time zones, large files/timeouts, and denial of forbidden access. Review [type guarantees](../product/connector-guarantees.md) for sensitive precision such as financial decimals. Test each actual source server.

### How user SQL runs

The runtime lock includes `sqlglot`. SQL previews and materialization use the local queue or cluster workers. API and workers need shared access to registrations, uploaded databases and the encryption key. Upgrade API and worker images together.

Values use database parameter binding. Identifier substitution is unsupported. Prism checks allowed tables and functions in the parsed AST and can reject unsupported vendor syntax before execution. JDBC uses common SELECT syntax and PreparedStatement. Use a read-only DB account and configure server-side statement timeouts. Driver connection/read timeout coverage varies.

SQL results are written to temporary Parquet files in bounded batches, then schemas are unified for final output. A first batch containing only NULLs preserves types discovered later. Allow roughly twice the maximum result size on worker scratch disk, plus collection and registration headroom. Very large individual values, rows or server-side aggregations may still need substantial memory.

Replacement files are revision-checked and must contain every currently allowed table. New tables require explicit authorization. Local old files have a 24-hour grace period and are collected on a subsequent upload. Old cluster objects follow retention/collection policy. Update workers and dispatchers with the API for scheduled refresh.

### Upgrade check for Trino

Check active Trino schedules before replacing an image. The optional profile pins Trino 0.341.0, which no longer requires orjson. Rebuild from a clean environment to avoid retaining old packages. Existing installations retain their installed packages and saved connections. A fresh default image can still read imported snapshots, but cannot refresh Trino sources. Settings → Data connections reports the missing driver.

Audit `backend/requirements-trino.lock` separately before enabling this connector. Run the Trino profile security audit manually to exercise a temporary Trino server before enabling scheduled refresh. For an approved deployment, use `docker build --build-arg PRISM_WITH_TRINO=true -t prism:trino .` or install `python -m pip install -r backend/requirements-trino.lock` in the application environment. Apply the same profile to the API, dispatcher and workers. Test a saved connection and a refresh before resuming schedules. Roll back with the previous image and keep the saved configuration.
