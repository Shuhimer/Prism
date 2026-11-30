# Connector capabilities and verification

**English** · [한국어](connector-guarantees.ko.md)

Connectors extract data from permitted sources into immutable snapshots. The default timeout is 60 seconds, configurable from 1 to 3,600. Snapshot consistency across sources, forced cancellation and lossless conversion depend on the driver. Check the UI or `/api/connectors` capabilities for the configured type.

| Connector | Extraction and repository coverage | Check on your deployment |
| --- | --- | --- |
| PostgreSQL | Full extract or refresh the same logical ID. Disposable PostgreSQL integration and Arrow type tests. | Read grants, NUMERIC precision, time zone, load and timeout |
| MySQL / MariaDB | SQLAlchemy full extract/refresh, driver and configuration contracts | Server version, DECIMAL, isolation and cancellation |
| Oracle | SQLAlchemy full extract/refresh and type/configuration contracts | NUMBER/date, thin driver and grants |
| SQL Server | FreeTDS ODBC extract/refresh and type/configuration contracts | Driver, TLS, encoding and precision |
| SQLite / DuckDB | Local database file extraction tests | Uploaded file, read-only access, locks |
| ClickHouse / Trino / Snowflake | SQLAlchemy extract/refresh, settings and type/path contracts | Remote network, roles, cost, cancellation |
| Custom JDBC | Registered JAR with hash verification, configuration checks and separate H2 smoke tool | JAR provenance, per-DB types, timeouts, JVM compatibility |
| S3 | Permitted bucket/prefix import with disposable S3-compatible integration | IAM, versioning, endpoint and transfer size |
| GCS / Azure Blob | Object snapshot with SDK and path restrictions | Cloud identity and access to actual objects |
| HTTPS / SFTP | File snapshot with response, timeout and path tests | Certificate/host key, credentials and size limits |
| Delta / Iceberg | Snapshot extraction from actual local test tables | Catalog, object store and nested types |
| BigQuery / Athena | Query result snapshots with SDK paging, format and budget contracts | Billing, permissions, source changes and cancellation |
| REST | Registered resource and page boundaries tested with mock responses | API-specific paging consistency and rate limits |

`remote_deployment_verified:false` means your production endpoint has not been tested. Compare sample values and aggregates against the source, especially fixed-point currency that could pass through floating point. For supported SQL refresh and incremental policies, see the dedicated [SQL refresh guide](sql-refresh.md). A snapshot connector alone does not imply CDC or direct live queries.
