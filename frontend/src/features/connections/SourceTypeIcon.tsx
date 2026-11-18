import type {CSSProperties} from 'react';
import { Boxes, Cable, ChartColumn, Cloud, CloudUpload, Database, DatabaseBackup, FileDown, FolderSync, GitCompareArrows, Layers3, Network, Plug, ScanSearch, SearchCode, Snowflake, Webhook, type LucideIcon } from 'lucide-react';
import postgresMark from '../../assets/source-icons/postgresql.svg';
import mysqlMark from '../../assets/source-icons/mysql.svg';
import mariaMark from '../../assets/source-icons/mariadb.svg';
import sqlServerMark from '../../assets/source-icons/microsoftsqlserver.svg';
import sqliteMark from '../../assets/source-icons/sqlite.svg';
import './sourceTypeIcon.css';

type SourceTypeMetadata = {label: string; icon: LucideIcon; mark?: string};
/** Official local marks where available; functional Lucide symbols for other families. */
export const sourceTypeMetadata: Readonly<Record<string, SourceTypeMetadata>> = {
  postgres: {label:'PostgreSQL',icon:Database,mark:postgresMark},
  mysql: {label:'MySQL',icon:Database,mark:mysqlMark},
  mariadb: {label:'MariaDB',icon:Database,mark:mariaMark},
  oracle: {label:'Oracle',icon:Database},
  sqlserver: {label:'SQL Server',icon:Database,mark:sqlServerMark},
  sqlite: {label:'SQLite',icon:DatabaseBackup,mark:sqliteMark},
  duckdb: {label:'DuckDB',icon:DatabaseBackup},
  clickhouse: {label:'ClickHouse',icon:ChartColumn},
  trino: {label:'Trino',icon:Network},
  snowflake: {label:'Snowflake',icon:Snowflake},
  bigquery: {label:'BigQuery',icon:SearchCode},
  athena: {label:'Amazon Athena',icon:ScanSearch},
  jdbc: {label:'Custom JDBC',icon:Cable},
  s3: {label:'S3 / MinIO',icon:Boxes},
  gcs: {label:'Google Cloud Storage',icon:Cloud},
  azure: {label:'Azure Blob',icon:CloudUpload},
  https: {label:'HTTPS files',icon:FileDown},
  sftp: {label:'SFTP',icon:FolderSync},
  iceberg: {label:'Apache Iceberg',icon:Layers3},
  delta: {label:'Delta Lake',icon:GitCompareArrows},
  rest: {label:'REST JSON',icon:Webhook},
};
// Compatibility exports are derived from the single metadata record.
export const sourceTypeIcons = Object.fromEntries(Object.entries(sourceTypeMetadata).map(([kind,metadata])=>[kind,metadata.icon]));
export const sourceTypeLabels = Object.fromEntries(Object.entries(sourceTypeMetadata).map(([kind,metadata])=>[kind,metadata.label]));

export function SourceTypeIcon({kind, size = 18}: {kind: string; size?: number}) {
  const metadata = sourceTypeMetadata[kind.toLowerCase()];
  if(metadata?.mark) {
    const style:CSSProperties = {width:size,height:size,maskImage:`url("${metadata.mark}")`,WebkitMaskImage:`url("${metadata.mark}")`};
    return <span className="source-type-icon source-type-mark" style={style} aria-hidden="true"/>;
  }
  const Icon = metadata?.icon || Plug;
  return <Icon className="source-type-icon" size={size} aria-hidden="true" focusable="false"/>;
}
