# Data source addresses and prerequisites

English · [한국어](connector-sources.ko.md)

[Installation guide](../README.md) · [Connector installation](../04-connectors.md)

## Databases

For a remote database, enter its URI and permitted tables in connection settings. For SQLite and DuckDB, upload a database file. The addresses below are placeholders. URL-encode passwords and set TLS and driver parameters for the actual server.

| Database / kind | Example DSN or file | Prerequisite |
| --- | --- | --- |
| PostgreSQL / `postgres` | `postgresql://user:password@host:5432/db?sslmode=require` | Read-only account with schema and table access |
| MySQL / `mysql` | `mysql+pymysql://user:password@host:3306/db` | Check CA-based TLS and character set |
| MariaDB / `mariadb` | `mysql+pymysql://user:password@host:3306/db` | Compatible driver |
| Oracle / `oracle` | `oracle+oracledb://user:password@host:1521/?service_name=ORCLPDB1` | Thin mode by default. Test wallet or specialized authentication with your image and mounts |
| SQL Server / `sqlserver` | `mssql+pyodbc://user:password@host:1433/db?driver=FreeTDS` | Image includes FreeTDS. Check TDS, TLS and CA settings |
| SQLite / `sqlite` | Upload `.db`, `.sqlite` or `.sqlite3` | Complete, consistent database snapshot |
| DuckDB / `duckdb` | Upload `.duckdb` or `.db` | Database snapshot. External file access and automatic extension installation are disabled |
| ClickHouse / `clickhouse` | `clickhousedb://user:password@host:8123/db` | HTTP(S) SQL endpoint with applicable TLS options |
| Trino / `trino` | `trino://user@host:8080/catalog/schema` | Configure and verify the dialect's authentication and TLS options |
| Snowflake / `snowflake` | `snowflake://user:password@account/db/schema?warehouse=WH&role=ROLE` | Check warehouse access, authentication and billing |

A DSN without credentials illustrates the address format. Use the authentication appropriate to your deployment. Set read-only permissions on the database account as well as an allowed table list in Prism. User SQL operates on the permitted sources.

SQL datasets use manual or scheduled full snapshot refresh by default. An incremental pilot supports a single append-only table via SQLite, PostgreSQL or JDBC, with a unique integer key and integer watermark. Configure the key, watermark and retention row or time limit at registration. Refreshing a source does not automatically rebuild derived join or preparation outputs. See [SQL refresh](../../product/sql-refresh.md) for DirectQuery, CDC and arbitrary-query limitations.

### Upload or replace a SQLite or DuckDB snapshot

In administrator connections, choose SQLite or DuckDB, select a file and save. Prism populates the ordinary table list. In data management, select the connection, enter and test the query, then register it. A snapshot can contain 1–500 ordinary tables. Views and SQLite virtual tables are unsupported. `DATA_VIZ_MAX_UPLOAD_BYTES` defaults to 5 GiB.

Upload a consistent SQLite backup with WAL changes checkpointed. Prism does not read separate `.db-wal` or `.db-shm` files. Close DuckDB cleanly or create a consistent backup before uploading. Encrypted or incompatible files are rejected.

Local installations store the file under `connection-files/` on the data volume. Cluster installations use a workspace `connections/` object in shared S3. Workers use integrity checks and cache pins across pods. Retention protects referenced objects. Deleting a connection removes the local source file, or makes its S3 object eligible for garbage collection after the grace period. Previously imported Parquet datasets remain available.

To replace the file, upload and save a new snapshot on the same connection. The dispatcher or local scheduler detects the change and refreshes eligible SQL datasets in sequence, including changes that arrive during an active build. This does not require a separate periodic schedule. Uploading a file also migrates a legacy path-based connection.

## Files, object stores, lakehouses and APIs

Each registered connection belongs to its workspace. For file sources, choose a supported CSV, Parquet, JSON or Excel file and check the connector's extension and size limits. A partitioned directory cannot be specified as one file.

| Source / kind | Connection fields | Requirements |
| --- | --- | --- |
| File upload | No saved connection | Browser upload to API or optional direct S3 upload |
| Server import | Local `DATA_VIZ_IMPORT_ROOT` | Readable file under the approved root. Use the S3 inbox procedure in cluster mode |
| S3 / `s3` | `bucket`, `prefix`, optional `region`, `endpoint_url` | Access key, secret and optional session token in the UI, or policy-approved service IAM |
| GCS / `gcs` | `bucket`, `prefix` | ADC or workload identity with Storage read permission |
| Azure Blob / `azure` | `container`, `prefix`, `connection_string` | Encrypted connection string entered in the UI |
| HTTPS file / `https` | `base_url`, `prefix` | Direct HTTPS URL. Redirects unsupported |
| SFTP / `sftp` | `host`, `port`, `username`, `root`, `prefix`, `password`, `known_hosts_path` | Password and verified host-key file. Usual port 22 |
| Iceberg / `iceberg` | `catalog_properties`, `credential`, `tables` | Supported catalog, such as REST, and read access to underlying files |
| Delta Lake / `delta` | `tables`, `tables_map` | Read access to the transaction log and data files |
| BigQuery / `bigquery` | `billing_project`, `location`, `maximum_bytes_billed`, `tables` | ADC, query-job creation, read access and billing project |
| Athena / `athena` | `region`, `workgroup`, `output_location`, `tables` | IAM, Glue catalog, S3 access for source and query results, and billing |
| REST JSON / `rest` | `base_url`, `token`, `tables`, `resources`, `max_pages` | Supported JSON records and pagination, optional bearer token |

REST supports specific JSON response and pagination formats. Adapt sources that need OAuth handshakes, GraphQL or custom pagination to a supported API or file. Streaming subscriptions such as Kafka are outside these connector types.

Use the examples beside the UI fields. Iceberg takes catalog properties JSON and a separate credential. Delta maps table names to paths in JSON. REST takes a base URL and resource-path JSON. Enter these in the UI.

In cluster mode, GCS, BigQuery, Athena, Delta, Iceberg and S3 without explicit keys require a [shared cloud identity policy](connector-drivers.md#shared-cloud-identity-policy). For file-based GCS/BigQuery ADC, mount the credential on **both API and workers** and set `GOOGLE_APPLICATION_CREDENTIALS`. Use an overlay or custom image for generic mounts. With workload identity, configure `serviceAccount.annotations` and cloud IAM binding. Obtain SFTP host keys from a trusted source and verify fingerprints before connecting.
