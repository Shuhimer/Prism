"""Read-only connection probes. No datasets, SQL mutations, or credential-bearing errors."""
from pathlib import Path
from fastapi import HTTPException
from ... import accounts
from . import repository as registry
from .schemas import SQL, SFTP_PORT, SFTP_ROOT
from .drivers import connection_args


def authorize(alias,revision):
    accounts.require_admin()
    row=registry.get(alias)
    if row['revision']!=revision:raise HTTPException(409,'Connection changed. Reload before testing.')
    if not row['enabled']:raise HTTPException(409,'Enable the connection before testing.')
    return row


def run(payload):
    row=authorize(payload['alias'],payload['revision'])
    entry={**registry.public(row)['settings'],'kind':row['kind'],'_registry_alias':row['alias']}
    import json
    entry['_database_file']=json.loads(row['settings']).get('_database_file')
    try:
        scope=probe(entry,row['timeout_seconds'])
    except ImportError:
        raise HTTPException(503,'The connector driver is not installed on this worker. Install the matching connector dependencies and retry.') from None
    except Exception:
        # Driver exceptions frequently echo URI/passwords; never publish their text.
        raise HTTPException(422,'Connection test failed. Check the address, credentials, allowed resource, driver and network access from the worker.') from None
    latest=registry.get(row['alias'])
    if latest['revision']!=row['revision']:raise HTTPException(409,'Connection changed during testing. Test the saved version again.')
    return {'ok':True,'revision':row['revision'],'scope':scope,'message':'Connection verified. Import permissions and full extraction must be checked with the intended dataset.'}


def probe(entry,timeout):
    registry.require_cloud_access(entry)
    kind=entry['kind'];get=lambda field,required=True:registry.credential(entry,field,required)
    if kind in {'sqlite','duckdb'}:
        from .files import resolve, inspect_file
        with resolve(entry.get('_database_file')) as path:inspect_file(path,kind)
        return 'uploaded database / regular table metadata'
    if kind in SQL:
        if kind=='postgres':
            import psycopg
            with psycopg.connect(get('dsn'),connect_timeout=timeout) as connection:
                connection.execute('SET TRANSACTION READ ONLY')
                connection.execute("SELECT set_config('statement_timeout', %s, true)",(str(timeout*1000),))
                connection.execute('SELECT 1').fetchone()
        else:
            from sqlalchemy import create_engine, text
            from sqlalchemy.pool import NullPool
            dsn=get('dsn')
            args=connection_args(kind,timeout)
            engine=create_engine(dsn,connect_args=args,poolclass=NullPool)
            try:
                with engine.connect() as connection:connection.execute(text('SELECT 1 FROM DUAL' if kind=='oracle' else 'SELECT 1')).fetchone()
            finally:engine.dispose()
        return 'database login + SELECT 1'
    if kind=='s3':
        import boto3
        from botocore.config import Config
        from ...net_safety import check_s3_endpoint
        check_s3_endpoint(entry)
        with boto3.client('s3',endpoint_url=entry.get('endpoint_url') or None,region_name=entry.get('region') or None,**registry.aws_credentials(entry),config=Config(connect_timeout=timeout,read_timeout=timeout,retries={'max_attempts':0})) as client:
            client.list_objects_v2(Bucket=entry['bucket'],Prefix=entry.get('prefix',''),MaxKeys=1)
        return 'bucket / prefix listing'
    if kind=='gcs':
        from google.cloud import storage
        with storage.Client() as client:
            next(iter(client.list_blobs(entry['bucket'],prefix=entry.get('prefix',''),max_results=1,timeout=timeout)),None)
        return 'bucket / prefix listing'
    if kind=='azure':
        from azure.storage.blob import BlobServiceClient
        with BlobServiceClient.from_connection_string(get('connection_string'),connection_timeout=timeout,read_timeout=timeout) as client:
            client.get_container_client(entry['container']).get_container_properties(timeout=timeout)
        return 'container metadata'
    if kind=='sftp':
        import paramiko
        with paramiko.SSHClient() as client:
            client.load_system_host_keys();client.load_host_keys(entry['known_hosts_path']);client.set_missing_host_key_policy(paramiko.RejectPolicy())
            client.connect(entry['host'],port=entry.get('port',SFTP_PORT),username=entry['username'],password=get('password'),timeout=timeout,auth_timeout=timeout,banner_timeout=timeout,look_for_keys=False,allow_agent=False)
            with client.open_sftp() as sftp:
                sftp.get_channel().settimeout(timeout)
                sftp.stat(entry.get('root') or SFTP_ROOT)
        return 'SFTP login / root metadata'
    if kind in {'https','rest'}:
        import requests
        headers={};url=entry['base_url'].rstrip('/')
        if kind=='rest':
            resource=entry['resources'][entry['tables'][0]]
            url+='/'+resource.lstrip('/')
            token=get('token',False)
            if token:headers['Authorization']='Bearer '+token
        from ...net_safety import safe_request
        with safe_request('HEAD' if kind=='https' else 'GET',url,headers=headers,timeout=timeout,stream=True) as response:
            if not 200<=response.status_code<300:raise ValueError('Endpoint did not accept probe')
        return 'HTTP endpoint headers (no data extraction)'
    if kind=='iceberg':
        from pyiceberg.catalog import load_catalog
        props=dict(entry['catalog_properties']);value=get('credential',False)
        if value:props['credential']=value
        props.setdefault('rest.timeout',str(timeout))
        load_catalog(entry['_registry_alias'],**props).load_table(entry['tables'][0]).schema()
        return 'first allowed table metadata'
    if kind=='delta':
        from deltalake import DeltaTable
        DeltaTable(entry['tables_map'][entry['tables'][0]]).schema()
        return 'first allowed table metadata (SDK timeout policy)'
    if kind=='bigquery':
        from google.cloud import bigquery
        with bigquery.Client(project=entry['billing_project']) as client:client.get_table(entry['tables'][0],timeout=timeout)
        return 'first allowed table metadata'
    if kind=='athena':
        import boto3
        from botocore.config import Config
        with boto3.client('athena',region_name=entry['region'],config=Config(connect_timeout=timeout,read_timeout=timeout,retries={'max_attempts':0})) as client:client.get_work_group(WorkGroup=entry['workgroup'])
        return 'Athena workgroup metadata'
    if kind=='jdbc':
        import os,re,jpype
        root=Path(os.environ.get('PRISM_JDBC_DRIVER_DIR','/app/jdbc-drivers')).resolve();jar=(root/entry['jar']).resolve()
        if not jar.is_relative_to(root) or not jar.is_file() or jar.suffix.lower()!='.jar':raise ValueError('Driver not provisioned')
        if not re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+',entry['driver_class']):raise ValueError('Driver class')
        from .jvm import ensure_jvm
        ensure_jvm(jar)
        jpype.JClass(entry['driver_class']);manager=jpype.JClass('java.sql.DriverManager');manager.setLoginTimeout(timeout)
        connection=manager.getConnection(get('jdbc_url'),get('username'),get('password'))
        try:
            connection.setReadOnly(True)
            if not connection.isValid(timeout):raise ValueError('Connection not valid')
        finally:connection.close()
        return 'JDBC read-only login / validation'
    raise ValueError('Unknown connector')
