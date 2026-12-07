# Register and maintain data connections

**English** · [한국어](data-connections.ko.md)

Open **Settings → Data connections** as a workspace administrator. Configure named connections in the UI even on a minimal installation. Members import permitted tables, objects or resources without reading credentials. Deployment operators supply JDBC drivers and the encryption key. [Import a query dataset](query-datasets.md) · [Install connector dependencies](../install/04-connectors.md)

## Register and test

1. Choose **Add connection**, enter a name and search the database, storage or lakehouse/API groups.
2. Enter permitted tables one per line, usually `schema.table`. Uploaded SQLite uses names such as `main.orders`, and BigQuery uses `project.dataset.table`. For object storage specify the bucket/container and permitted path.
3. Fill the required fields marked with an asterisk. SQLite and DuckDB take an uploaded file. S3 accepts an access key/secret pair or runtime IAM identity. GCS, BigQuery and Athena use deployment credentials.
4. Save and run **Test connection**. Read which check succeeded, then import an actual table or file in Data Management to verify extraction permissions. Save changes before testing.

A new connection uses timeout 60 seconds when left blank. An import inherits the saved timeout unless overridden for that run. Reopening a connection shows ordinary values but leaves secret fields blank. Leave them blank to retain credentials or enter replacements. Creating a connection requires the actual secret values.

### Address examples

Placeholder hosts, accounts, ports and database names illustrate the syntax. Replace them with your actual configuration.

| Database | Example |
| --- | --- |
| PostgreSQL | `postgresql://reader:password@db.example.com:5432/analytics` |
| MySQL / MariaDB | `mysql+pymysql://reader:password@db.example.com:3306/analytics` |
| Oracle | `oracle+oracledb://reader:password@db.example.com:1521/?service_name=ORCLPDB1` |
| SQL Server | `mssql+pyodbc://reader:password@db.example.com:1433/analytics?driver=FreeTDS` |
| ClickHouse | `clickhousedb://reader:password@db.example.com:8123/analytics` |
| Trino | `trino://reader@db.example.com:8080/catalog/schema` |
| Snowflake | `snowflake://reader:password@account/database/schema?warehouse=WH&role=ROLE` |
| Custom JDBC | `jdbc:postgresql://db.example.com:5432/analytics` |

For JDBC, also specify the registered JAR filename, driver class, username and password. Real defaults include SFTP port 22 and permitted root `/`, and REST maximum pages 10,000. Clearing an override restores its default. Uploading a SQLite/DuckDB file replaces the stored file only when you select a replacement.

### REST resources

Supply an HTTPS base URL. Add one unique resource name and path per row, for example `orders` and `/orders`. Use a leading slash and omit full URLs, query strings and parent traversal. Legacy advanced mappings use the same allowlisted name as the JSON key, e.g. `{"orders":"/orders"}`. Data Management preselects the resource if only one is allowed. Select **Import from connection** to register it.

The connection test inspects the first resource's GET response headers. Verify JSON rows and pagination via an actual import.

## Change, disable or remove

Name and type are fixed once saved. Disable the connection to stop new imports and online refreshes while keeping snapshots. Delete requires confirmation and is blocked when a registered online source refers to the connection. Disable it or remove the source registration first. A revision conflict prompts you to reload.

## Replace a SQLite or DuckDB source file

Select the existing connection, upload its new database file and save. Previously permitted tables must still exist. New tables require an explicit allowlist change. A refreshable SQL dataset detects replacement and re-queries the same named connection. Monitor queued, running or failed builds in refresh history. Several datasets may refresh sequentially.

A successful build publishes a new version under the same dataset ID, so connected charts and dashboards pick it up. Failure or a conflicting schema leaves the last successful version available. A fixed snapshot remains fixed. Register the SQL as a refreshable dataset to follow future replacements and connect the relevant charts. After saving, the upload field clears and the stored filename remains visible.

For schedules, use execution-time date or timestamp placeholders instead of editing SQL every day. [Query parameters and examples](query-datasets.md)
