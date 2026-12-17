"""One public connector form catalog and strict configuration contracts."""
import json
import re
from urllib.parse import urlsplit
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

SFTP_PORT = 22
SFTP_ROOT = '/'
REST_MAX_PAGES = 10_000

SQL = {'postgres':'postgresql','mysql':'mysql+pymysql','mariadb':'mysql+pymysql','oracle':'oracle+oracledb','sqlserver':'mssql+pyodbc','sqlite':'sqlite','duckdb':'duckdb','clickhouse':'clickhousedb','trino':'trino','snowflake':'snowflake'}
NAMES = {'postgres':'PostgreSQL','mysql':'MySQL','mariadb':'MariaDB','oracle':'Oracle','sqlserver':'SQL Server','sqlite':'SQLite','duckdb':'DuckDB','clickhouse':'ClickHouse','trino':'Trino','snowflake':'Snowflake','s3':'S3 / MinIO','gcs':'Google Cloud Storage','azure':'Azure Blob','https':'HTTPS files','sftp':'SFTP','jdbc':'Custom JDBC','iceberg':'Apache Iceberg','delta':'Delta Lake','bigquery':'BigQuery','athena':'Amazon Athena','rest':'REST JSON'}
def field(key,label,type='text',required=False,placeholder='',default_value=None):
    result=dict(key=key,label=label,type=type,required=required,placeholder=placeholder)
    if default_value is not None:
        result['default_value']=default_value
        result['placeholder']=str(default_value)
    return result
TABLES=field('tables','Allowed tables / resources','lines',True,'analytics.orders')
URI_EXAMPLES = {
 'postgres':'postgresql://reader:password@db.example.com:5432/analytics',
 'mysql':'mysql+pymysql://reader:password@db.example.com:3306/analytics',
 'mariadb':'mysql+pymysql://reader:password@db.example.com:3306/analytics',
 'oracle':'oracle+oracledb://reader:password@db.example.com:1521/?service_name=ORCLPDB1',
 'sqlserver':'mssql+pyodbc://reader:password@db.example.com:1433/analytics?driver=FreeTDS',
 'clickhouse':'clickhousedb://reader:password@db.example.com:8123/analytics',
 'trino':'trino://reader@db.example.com:8080/catalog/schema',
 'snowflake':'snowflake://reader:password@account/database/schema?warehouse=WH&role=ROLE',
}
RESOURCE=field('resource_id','Source concurrency group',placeholder='sales-warehouse')
FIELDS={k:[TABLES,field('dsn','Connection URI','secret',True,URI_EXAMPLES.get(k,'')),RESOURCE] for k in SQL}
for kind in ['sqlite','duckdb']:
    FIELDS[kind]=[field('file_name','Database file','file',True),{**TABLES,'required':False},RESOURCE]
FIELDS.update({
 's3':[field('bucket','Bucket',required=True),field('prefix','Allowed prefix'),field('region','Region'),field('endpoint_url','Endpoint URL',placeholder='https://s3.example.com:9000'),field('access_key_id','Access key ID','secret'),field('secret_access_key','Secret access key','secret'),field('session_token','Session token','secret')],
 'gcs':[field('bucket','Bucket',required=True),field('prefix','Allowed prefix')],
 'azure':[field('container','Container',required=True),field('prefix','Allowed prefix'),field('connection_string','Connection string','secret',True,'DefaultEndpointsProtocol=https;AccountName=account;AccountKey=key;EndpointSuffix=core.windows.net')],
 'https':[field('base_url','Base URL',required=True,placeholder='https://files.example.com'),field('prefix','Allowed prefix')],
 'sftp':[field('host','Host',required=True,placeholder='sftp.example.com'),field('port','Port','number',default_value=SFTP_PORT),field('username','Username',required=True),field('root','Allowed root',default_value=SFTP_ROOT),field('prefix','Allowed prefix'),field('known_hosts_path','Known hosts file',required=True),field('password','Password','secret',True)],
 'jdbc':[TABLES,RESOURCE,field('jar','Registered JAR filename',required=True),field('driver_class','Driver class',required=True),field('jdbc_url','JDBC URL','secret',True,'jdbc:postgresql://db.example.com:5432/analytics'),field('username','Username','secret',True),field('password','Password','secret',True)],
 'iceberg':[TABLES,field('catalog_properties','Catalog properties','json',True,'{"type":"rest","uri":"https://catalog.example.com"}'),field('credential','Catalog credential','secret')],
 'delta':[TABLES,field('tables_map','Table locations','json',True,'{"analytics.orders":"s3://bucket/orders"}')],
 'bigquery':[TABLES,field('billing_project','Billing project',required=True),field('location','Location'),field('maximum_bytes_billed','Maximum billed bytes','number')],
 'athena':[TABLES,field('region','Region',required=True),field('workgroup','Workgroup',required=True),field('output_location','Query result S3 location',required=True,placeholder='s3://query-results/prism/')],
 'rest':[TABLES,field('base_url','Base URL',required=True,placeholder='https://api.example.com'),field('resources','Resource paths','json',True,'{"orders":"/orders"}'),field('max_pages','Maximum pages','number',default_value=REST_MAX_PAGES),field('token','Bearer token','secret')],
})
# JDBC credentials and drivers are separate; drivers remain deployment-controlled.
def catalog():
    from .drivers import driver_available
    return [{'kind':k,'driver_available':driver_available(k),'label':NAMES[k],'group':'Database' if k in SQL or k=='jdbc' else 'Storage' if k in {'s3','gcs','azure','https','sftp'} else 'Lakehouse / API','fields':v,'authentication':'Deployment identity' if k in {'gcs','bigquery','athena','delta'} else 'Connection credentials'} for k,v in FIELDS.items()]
class ConnectionSpec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    alias:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,63}$')
    kind:str=Field(max_length=32)
    settings:dict=Field(default_factory=dict)
    secrets:dict[str,str|None]=Field(default_factory=dict,repr=False)
    timeout_seconds:int=Field(default=60,ge=1,le=3600)
    enabled:bool=True
    revision:int=Field(default=0,ge=0)
class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1)

def validate(spec, secrets):
    fields=FIELDS.get(spec.kind)
    if not fields:raise HTTPException(422,'Unsupported connection type.')
    plain={f['key']:f for f in fields if f['type']!='secret'}
    private={f['key']:f for f in fields if f['type']=='secret'}
    if set(spec.settings)-plain.keys() or set(secrets)-private.keys() or set(spec.secrets)-private.keys():raise HTTPException(422,'Unsupported connection fields.')
    if len(json.dumps(spec.settings))>64000 or any(len(v)>16384 for v in secrets.values()):raise HTTPException(422,'Connection settings are too large.')
    for key,f in plain.items():
        value=spec.settings.get(key)
        if f['required'] and not value:raise HTTPException(422,'Required connection fields are missing.')
        if value is None:continue
        valid=(isinstance(value,str) and len(value)<=4096) if f['type'] in {'text','file'} else (type(value) is int and value>0) if f['type']=='number' else (isinstance(value,list) and len(value)<=500 and all(isinstance(v,str) and 0<len(v)<=300 for v in value)) if f['type']=='lines' else isinstance(value,dict)
        if not valid:raise HTTPException(422,'Invalid connection field type or length.')
    if any(f['required'] and not secrets.get(k) for k,f in private.items()):raise HTTPException(422,'Required connection credentials are missing.')
    for key in ['base_url','endpoint_url']:
        if spec.settings.get(key):
            try:u=urlsplit(spec.settings[key]);valid=u.scheme in {'http','https'} and bool(u.hostname) and not u.username and not u.password and not u.query and not u.fragment
            except ValueError:valid=False
            if not valid or spec.kind in {'https','rest'} and u.scheme!='https':raise HTTPException(422,'Use a valid endpoint URL without credentials or query parameters.')
            if spec.kind in {'https','rest','s3'}:
                from ...net_safety import validate_host_form
                validate_host_form(spec.settings[key])
    prefix=spec.settings.get('prefix','')
    if prefix.startswith('/') or '..' in prefix.split('/') or '\\' in prefix:raise HTTPException(422,'Use a relative allowed prefix without parent traversal.')
    if spec.settings.get('port',22)>65535:raise HTTPException(422,'Invalid port.')
    if spec.kind in SQL and spec.kind not in {'sqlite','duckdb'} and not secrets['dsn'].startswith(SQL[spec.kind]+'://'):raise HTTPException(422,'Connection URI does not match the selected database driver.')
    if (spec.kind in SQL or spec.kind=='jdbc') and any('.' not in t or not all(t.split('.',1)) for t in spec.settings['tables']):raise HTTPException(422,'Use schema.table for SQL table names.')
    if spec.kind=='s3' and bool(secrets.get('access_key_id'))!=bool(secrets.get('secret_access_key')):raise HTTPException(422,'Provide both S3 access key and secret key, or use deployment identity.')
    if spec.kind in {'delta','rest'}:
        mapping=spec.settings['tables_map' if spec.kind=='delta' else 'resources']
        if any(not isinstance(mapping.get(table),str) or not mapping[table] for table in spec.settings['tables']):raise HTTPException(422,'Provide a location for every allowed resource.')
        if spec.kind=='rest' and any(not isinstance(v,str) or not v.startswith('/') or v.startswith('//') or '://' in v or '..' in v.split('/') or '?' in v or '#' in v for v in mapping.values()):raise HTTPException(422,'Use relative resource paths without query strings or parent traversal.')
    if spec.kind=='iceberg' and any(not isinstance(v,str) for v in spec.settings['catalog_properties'].values()):raise HTTPException(422,'Catalog properties must have string values.')
    if spec.kind=='bigquery' and any(len(t.split('.'))!=3 for t in spec.settings['tables']):raise HTTPException(422,'Use project.dataset.table for BigQuery.')
    # Avoid credentials leaking through public JSON fields; identity secrets have dedicated inputs.
    def inspect(value):
        if isinstance(value,dict):
            for k,v in value.items():
                if re.search(r'password|secret|token|credential|access.?key',k,re.I):raise HTTPException(422,'Use dedicated credential fields; secrets cannot be stored in public settings.')
                inspect(v)
        elif isinstance(value,(list,tuple)):
            for v in value:inspect(v)
        elif isinstance(value,str) and '://' in value:
            try:u=urlsplit(value)
            except ValueError:raise HTTPException(422,'Invalid connection location.') from None
            if u.username or u.password or u.query:raise HTTPException(422,'Do not include credentials or query strings in public locations.')
    inspect(spec.settings)
